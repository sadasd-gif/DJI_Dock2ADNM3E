"""
TCL线程问题修复工具

解决Tcl_AsyncDelete: async handler deleted by the wrong thread错误
"""
import os
import sys
import logging
import subprocess
import tempfile

logger = logging.getLogger('tcl_fix')

def convert_image_with_subprocess(input_path, output_path, width=800):
    """使用子进程转换图像，避免Tcl线程问题
    
    Args:
        input_path: 输入图像路径
        output_path: 输出图像路径
        width: 输出图像宽度
    
    Returns:
        bool: 转换是否成功
    """
    try:
        # 检查文件是否存在
        if not os.path.exists(input_path):
            logger.error(f"输入图像文件不存在: {input_path}")
            return False
            
        # 确保输出目录存在
        output_dir = os.path.dirname(output_path)
        os.makedirs(output_dir, exist_ok=True)
        
        # 使用临时脚本运行PIL代码，显式指定UTF-8编码
        with tempfile.NamedTemporaryFile(suffix='.py', delete=False, mode='w', encoding='utf-8') as script_file:
            script = f"""# -*- coding: utf-8 -*-
import sys
from PIL import Image

try:
    # 打开图像
    img = Image.open(r"{input_path}")
    
    # 如果是RGBA图像，转换为RGB
    if img.mode == 'RGBA':
        img = img.convert('RGB')
    
    # 调整大小
    width, height = img.size
    new_width = {width}
    new_height = int(height * (new_width / width))
    img = img.resize((new_width, new_height))
    
    # 保存为JPG
    img.save(r"{output_path}", "JPEG", quality=90)
    
    # 关闭图像
    img.close()
    
    print("SUCCESS")
except Exception as e:
    print(f"ERROR: {{str(e)}}")
    sys.exit(1)
"""
            script_file.write(script)
            script_path = script_file.name
        
        # 使用显式编码运行脚本作为单独进程
        result = subprocess.run([sys.executable, script_path], 
                              capture_output=True, 
                              text=True,
                              encoding='utf-8')
        
        # 删除临时脚本
        try:
            os.unlink(script_path)
        except:
            pass
        
        # 检查结果
        if result.returncode == 0 and "SUCCESS" in result.stdout:
            return True
        else:
            logger.error(f"图像转换失败: {result.stderr}")
            return False
    
    except Exception as e:
        logger.error(f"使用子进程转换图像失败: {str(e)}")
        return False

def gdal_convert_image(input_path, output_path, width=800):
    """使用GDAL转换图像
    
    Args:
        input_path: 输入图像路径
        output_path: 输出图像路径
        width: 输出图像宽度
    
    Returns:
        bool: 转换是否成功
    """
    try:
        # 使用GDAL命令转换图像
        cmd = [
            "gdal_translate", 
            "-of", "JPEG", 
            "-scale",
            "-outsize", str(width), "0",  # 设置宽度，高度自适应
            input_path, 
            output_path
        ]
        
        logger.info(f"执行GDAL命令: {' '.join(cmd)}")
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        
        if os.path.exists(output_path):
            return True
        else:
            logger.error(f"GDAL转换失败，输出文件不存在: {output_path}")
            return False
    
    except Exception as e:
        logger.error(f"使用GDAL转换图像失败: {str(e)}")
        return False 