#!/bin/bash

# ============================================
# 快速修复MediaMTX问题
# ============================================

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

echo ""
echo "========================================"
echo "🔧 修复MediaMTX问题"
echo "========================================"
echo ""

# 检查当前mediamtx
if [ -f "mediamtx" ]; then
    echo "检查现有mediamtx文件..."
    FILE_TYPE=$(file mediamtx)
    echo "文件类型: $FILE_TYPE"
    
    if echo "$FILE_TYPE" | grep -q "Mach-O"; then
        echo -e "${RED}❌ 这是Mac版本的MediaMTX，不能在Linux上运行${NC}"
        echo ""
        echo "正在备份并下载Linux版本..."
        mv mediamtx mediamtx.mac.backup
        echo -e "${GREEN}✅ 已备份为 mediamtx.mac.backup${NC}"
    elif echo "$FILE_TYPE" | grep -q "ELF"; then
        echo -e "${GREEN}✅ 这是Linux版本，但可能有问题${NC}"
        echo ""
        read -p "是否重新下载？(y/n): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            mv mediamtx mediamtx.old.backup
            echo -e "${GREEN}✅ 已备份为 mediamtx.old.backup${NC}"
        else
            echo "保持现有文件"
            exit 0
        fi
    else
        echo -e "${YELLOW}⚠️  无法识别的文件类型${NC}"
        mv mediamtx mediamtx.unknown.backup
        echo -e "${GREEN}✅ 已备份为 mediamtx.unknown.backup${NC}"
    fi
else
    echo "未找到mediamtx文件，将下载新的"
fi

# 下载Linux版本
echo ""
chmod +x 下载MediaMTX-Linux.sh
./下载MediaMTX-Linux.sh

echo ""
echo "========================================"
echo "🎉 修复完成！"
echo "========================================"
echo ""
echo "现在可以启动前端服务："
echo "  python3 frontend_server.py"
echo ""
echo "或使用systemd服务："
echo "  sudo systemctl restart dj-dock2-frontend"
echo ""
