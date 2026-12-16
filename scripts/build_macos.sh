#!/usr/bin/env bash
# 构建「AI直播」(AIzb) macOS Apple Silicon (ARM64) 原生 .app 与 .dmg 安装镜像
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_EXE="${PYTHON_EXE:-python3}"
DIST_DIR="$ROOT_DIR/dist/macOS"
BUILD_DIR="$ROOT_DIR/build"
BIN_STAGE="$BUILD_DIR/bin_stage_macos"

ARCH="$(uname -m)"
if [[ "$ARCH" != "arm64" ]]; then
  echo "错误：当前宿主机架构为 $ARCH，必须使用 Apple Silicon (arm64) 环境构建！"
  exit 1
fi

echo "=== [Build macOS ARM64] Python: $($PYTHON_EXE --version) | Arch: $ARCH ==="
"$PYTHON_EXE" -c "import onnxruntime as ort; p=ort.get_available_providers(); print('Providers:', p); assert 'CoreMLExecutionProvider' in p"

rm -rf "$BIN_STAGE" "$DIST_DIR"
mkdir -p "$BIN_STAGE" "$DIST_DIR"

# 收集自包含静态 ARM64 ffmpeg（优先 imageio-ffmpeg，避免 Homebrew /opt/homebrew 动态库依赖）
FFMPEG_SRC="$("$PYTHON_EXE" -c "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())" 2>/dev/null || true)"
if [[ -n "$FFMPEG_SRC" && -f "$FFMPEG_SRC" ]]; then
  cp -f "$FFMPEG_SRC" "$BIN_STAGE/ffmpeg"
  chmod +x "$BIN_STAGE/ffmpeg"
  echo "已暂存静态 ffmpeg: $(file "$BIN_STAGE/ffmpeg")"
  otool -L "$BIN_STAGE/ffmpeg" || true
  if otool -L "$BIN_STAGE/ffmpeg" | grep -q "/opt/homebrew"; then
    echo "警告：ffmpeg 存在 /opt/homebrew 动态库引用！"
    exit 1
  fi
elif command -v ffmpeg >/dev/null 2>&1; then
  cp -f "$(command -v ffmpeg)" "$BIN_STAGE/ffmpeg"
  chmod +x "$BIN_STAGE/ffmpeg"
else
  echo "警告：未找到静态 ffmpeg。"
fi

export AIZB_BIN_STAGE="$BIN_STAGE"
"$PYTHON_EXE" -m PyInstaller --noconfirm --clean \
  --distpath "$DIST_DIR" \
  --workpath "$BUILD_DIR/pyi_macos" \
  "$ROOT_DIR/packaging/macos/aizb_macos.spec"

APP_PATH="$DIST_DIR/AI直播.app"
if [[ ! -d "$APP_PATH" ]]; then
  echo "错误：未生成 $APP_PATH"
  exit 1
fi

# 确认主二进制为 arm64 原生架构
MAIN_BIN="$APP_PATH/Contents/MacOS/AI直播"
echo "主二进制架构检查: $(file "$MAIN_BIN")"
if ! file "$MAIN_BIN" | grep -q "arm64"; then
  echo "错误：主二进制不是 arm64 架构！"
  exit 1
fi

# 确认 Info.plist 正确合并且包含摄像头权限描述
plutil -lint "$APP_PATH/Contents/Info.plist"
grep -q "NSCameraUsageDescription" "$APP_PATH/Contents/Info.plist"

# Ad-hoc 签名以保证 Apple Silicon macOS 本地可执行校验通过
codesign --force --deep --sign - "$APP_PATH"
codesign --verify --deep --strict "$APP_PATH" || true

# 构造 DMG 暂存目录（含拖拽 Applications 快捷方式与备用诊断启动脚本）
DMG_STAGE="$BUILD_DIR/dmg_stage"
rm -rf "$DMG_STAGE"
mkdir -p "$DMG_STAGE"
cp -R "$APP_PATH" "$DMG_STAGE/"
ln -s /Applications "$DMG_STAGE/Applications"

cat > "$DMG_STAGE/诊断模式启动.command" <<'EOF'
#!/usr/bin/env bash
APP_DIR="/Applications/AI直播.app/Contents/MacOS"
if [[ ! -d "$APP_DIR" ]]; then
  APP_DIR="$(cd "$(dirname "$0")" && pwd)/AI直播.app/Contents/MacOS"
fi
"$APP_DIR/AI直播"
EOF
chmod +x "$DMG_STAGE/诊断模式启动.command"

DMG_OUT="$ROOT_DIR/dist/AIzb-v1.0.0-macOS-AppleSilicon.dmg"
rm -f "$DMG_OUT"
DMG_OK=0
for attempt in 1 2 3; do
  if hdiutil create -volname "AI直播 v1.0.0" -srcfolder "$DMG_STAGE" -ov -format UDZO "$DMG_OUT"; then
    DMG_OK=1
    break
  fi
  echo "hdiutil 第 $attempt 次生成 DMG 失败，等待 5 秒后重试..."
  sleep 5
done
if [[ "$DMG_OK" -ne 1 ]]; then
  echo "错误：DMG 镜像生成失败！"
  exit 1
fi

# 同步打包 .app zip 方便流水线归档与调试
APP_ZIP="$ROOT_DIR/dist/AIzb-v1.0.0-macOS-AppleSilicon-app.zip"
rm -f "$APP_ZIP"
(cd "$DIST_DIR" && ditto -c -k --sequesterRsrc --keepParent "AI直播.app" "$APP_ZIP")

shasum -a 256 "$DMG_OUT" "$APP_ZIP" > "$ROOT_DIR/dist/SHA256SUMS-macOS.txt"
cat "$ROOT_DIR/dist/SHA256SUMS-macOS.txt"
