"""
Blender içinden bağımlılıkları yüklemek için bu scripti çalıştırın
Blender > Scripting sekmesinde > New ile yeni bir script oluşturun ve bu kodu yapıştırın
"""

import subprocess
import sys
import os

# Blender'ın Python yolunu al
python_exe = sys.executable

# pip'i güncelle
print("pip güncelleniyor...")
subprocess.call([python_exe, "-m", "pip", "install", "--upgrade", "pip"])

# Bağımlılıkları yükle
print("Bağımlılıklar yükleniyor...")
subprocess.call([python_exe, "-m", "pip", "install", "requests>=2.31.0"])

print("Bağımlılıklar başarıyla yüklendi!")


