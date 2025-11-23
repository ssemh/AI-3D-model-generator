"""
Tripo AI entegrasyonu
Gerçek 3D model oluşturma için Tripo AI API kullanır
"""

import json
import requests
import time
import os
import tempfile
from typing import Dict, Any, Optional

# Tripo AI Python client'ını dene
try:
    from tripo import Client
    TRIPO_CLIENT_AVAILABLE = True
except ImportError:
    TRIPO_CLIENT_AVAILABLE = False
    print("Tripo AI Python client bulunamadı. 'pip install tripo' ile yükleyin.")

def generate_3d_model(api_key: str, prompt: str, output_format: str = "obj") -> str:
    """
    Tripo AI kullanarak 3D model oluşturur
    
    Args:
        api_key: Tripo AI API anahtarı
        prompt: Model açıklaması
        output_format: Çıktı formatı (obj, glb, stl)
    
    Returns:
        İndirilen model dosyasının yolu
    """
    
    # Önce Python client'ı dene (daha güvenilir)
    if TRIPO_CLIENT_AVAILABLE:
        try:
            return _generate_with_client(api_key, prompt, output_format)
        except Exception as e:
            print(f"Tripo client hatası, REST API deneniyor: {str(e)}")
    
    # REST API fallback
    # 1. Task oluştur
    task_id = _create_generation_task(api_key, prompt)
    
    if not task_id:
        raise Exception("Task oluşturulamadı")
    
    # 2. Task'ın tamamlanmasını bekle
    model_url = _wait_for_completion(api_key, task_id)
    
    if not model_url:
        raise Exception("Model oluşturulamadı")
    
    # 3. Model dosyasını kontrol et - URL mi yoksa dosya yolu mu?
    if os.path.exists(model_url):
        # Zaten bir dosya yolu, indirmeye gerek yok
        print(f"Tripo AI: Model zaten dosya sisteminde: {model_url}")
        return model_url
    elif model_url.startswith("http://") or model_url.startswith("https://"):
        # HTTP URL, indir
        print("Tripo AI: Model dosyası indiriliyor...")
        model_path = _download_model(model_url, output_format)
        print(f"Tripo AI: Model indirildi. Dosya yolu: {model_path}")
        return model_path
    else:
        # Ne URL ne de dosya yolu - hata
        raise Exception(f"Geçersiz model yolu: {model_url}")

def _generate_with_client(api_key: str, prompt: str, output_format: str = "obj") -> str:
    """Tripo AI Python client kullanarak model oluşturur"""
    
    # Geçici dosya oluştur
    temp_dir = tempfile.gettempdir()
    file_extension = output_format.lower() if output_format != "obj" else "glb"  # Tripo genellikle GLB döner
    temp_file = os.path.join(temp_dir, f"tripo_model_{int(time.time())}.{file_extension}")
    
    # API key'i environment variable olarak ayarla
    import os as os_module
    original_key = os_module.environ.get("TRIPO_API_KEY")
    os_module.environ["TRIPO_API_KEY"] = api_key
    
    try:
        with Client() as client:
            # Text-to-model task'ı oluştur
            task = client.text_to_model(prompt=prompt)
            print(f"Task ID: {task.task_id}")
            
            # Modelin hazır olmasını bekle
            max_wait = 300  # 5 dakika
            start_time = time.time()
            check_interval = 3
            
            while time.time() - start_time < max_wait:
                model_data = client.try_download_model(task.task_id)
                if model_data:
                    # Model dosyasını kaydet
                    model_data.save(temp_file)
                    print(f"Model indirildi: {temp_file}")
                    return temp_file
                
                elapsed = int(time.time() - start_time)
                if elapsed % 10 == 0:
                    print(f"Model oluşturuluyor... ({elapsed}s)")
                
                time.sleep(check_interval)
            
            raise Exception(f"Model oluşturma zaman aşımına uğradı ({max_wait} saniye)")
    
    finally:
        # Environment variable'ı geri yükle
        if original_key:
            os_module.environ["TRIPO_API_KEY"] = original_key
        elif "TRIPO_API_KEY" in os_module.environ:
            del os_module.environ["TRIPO_API_KEY"]

def _create_generation_task(api_key: str, prompt: str) -> Optional[str]:
    """Tripo AI'da yeni bir generation task'ı oluşturur"""
    
    try:
        # Tripo AI API endpoint'leri (farklı formatları deneyebilir)
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        
        # Tripo AI v2 API formatı - dokümantasyona göre "type" parametresi kullanılıyor
        # image_to_model için örnek var, text_to_model için benzer format
        possible_types = [
            "text_to_model",
            "text-to-model",
            "text_to_3d",
            "text-to-3d",
            "text2model",
            "text2mesh"
        ]
        
        request_formats = []
        for type_value in possible_types:
            # Format 1: Sadece type ve prompt (minimal)
            request_formats.append({
                "type": type_value,
                "prompt": prompt
            })
            
            # Format 2: type, prompt ve model_version
            request_formats.append({
                "type": type_value,
                "prompt": prompt,
                "model_version": "v2.5-20250123"  # Default version
            })
            
            # Format 3: Tam parametrelerle
            request_formats.append({
                "type": type_value,
                "prompt": prompt,
                "model_version": "v2.5-20250123",
                "texture": True,
                "pbr": True
            })
        
        last_error = None
        for i, data in enumerate(request_formats):
            try:
                response = requests.post(
                    "https://api.tripo3d.ai/v2/openapi/task",
                    headers=headers,
                    json=data,
                    timeout=30
                )
                
                print(f"Request format {i+1} denendi: {list(data.keys())}")
                print(f"Status: {response.status_code}")
                print(f"Response: {response.text[:400]}")
                
                if response.status_code == 200 or response.status_code == 201:
                    result = response.json()
                    task_id = (result.get("task_id") or 
                              result.get("id") or 
                              result.get("taskId") or
                              result.get("task") or
                              result.get("data", {}).get("task_id") or
                              result.get("result", {}).get("task_id"))
                    if task_id:
                        print(f"✅ Başarılı! Format {i+1} çalıştı. Task ID: {task_id}")
                        return str(task_id)
                
                # 400 hatası ama farklı bir mesaj ise
                if response.status_code == 400:
                    try:
                        error_data = response.json()
                        error_msg = error_data.get("message", "")
                        if "task type" not in error_msg.lower() and "not supported" not in error_msg.lower():
                            # Farklı bir hata - format doğru olabilir
                            last_error = f"Format {i+1} doğru görünüyor ama: {error_msg}"
                            continue
                    except:
                        pass
                    last_error = f"Format {i+1} başarısız: {response.text[:200]}"
                    continue
                
                if response.status_code in [401, 403]:
                    raise Exception(f"API anahtarı geçersiz: {response.status_code} - {response.text[:200]}")
                
            except requests.exceptions.RequestException as e:
                last_error = f"Format {i+1} bağlantı hatası: {str(e)}"
                continue
        
        # Tüm formatlar başarısız oldu
        raise Exception(f"""Tüm request formatları başarısız oldu. 

Lütfen şunları yapın:
1. Tripo AI platform.tripo3d.ai/docs adresindeki API dokümantasyonunu kontrol edin
2. 'text-to-model' endpoint'i için doğru request formatını bulun
3. API anahtarınızın doğru olduğundan emin olun

Son hata: {last_error}

Alternatif: Tripo AI yerine Gemini veya OpenAI kullanabilirsiniz (basit şekiller için).""")
            
    except Exception as e:
        if "API anahtarı" in str(e):
            raise
        raise Exception(f"Task oluşturma hatası: {str(e)}")

def _wait_for_completion(api_key: str, task_id: str, max_wait: int = 300) -> Optional[str]:
    """Task'ın tamamlanmasını bekler ve model URL'sini döndürür"""
    
    headers = {
        "Authorization": f"Bearer {api_key}"
    }
    
    start_time = time.time()
    check_interval = 3  # İlk kontrollerde daha sık kontrol et
    
    # Tripo AI v2 API - task durumu kontrol endpoint'leri
    endpoints = [
        f"https://api.tripo3d.ai/v2/openapi/task/{task_id}",  # Doğru endpoint
        f"https://api.tripo3d.ai/v1/tasks/{task_id}",
        f"https://api.tripo3d.ai/v1/generate/{task_id}",
    ]
    
    while time.time() - start_time < max_wait:
        for endpoint in endpoints:
            try:
                response = requests.get(
                    endpoint,
                    headers=headers,
                    timeout=30
                )
                
                if response.status_code == 200:
                    result = response.json()
                    
                    # Debug: Tüm yanıtı yazdır
                    print(f"Task durumu yanıtı: {json.dumps(result, indent=2)[:500]}")
                    
                    # Farklı status field isimlerini kontrol et
                    status = (result.get("status") or 
                             result.get("state") or 
                             result.get("task_status") or
                             result.get("data", {}).get("status"))
                    
                    print(f"Task durumu: {status}")
                    
                    if status in ["completed", "success", "done", "SUCCESS", "COMPLETED"]:
                        # Farklı URL field isimlerini kontrol et
                        model_url = (result.get("model_url") or 
                                   result.get("download_url") or 
                                   result.get("file_url") or
                                   result.get("result_url") or
                                   result.get("data", {}).get("model_url") or
                                   result.get("data", {}).get("download_url") or
                                   result.get("result", {}).get("model_url"))
                        
                        if model_url:
                            print(f"Model URL/Path bulundu: {model_url}")
                            # URL veya dosya yolu olabilir, her ikisini de destekle
                            return model_url
                        else:
                            # URL yoksa, model data içinde olabilir veya farklı bir field'da
                            print("Model URL bulunamadı, alternatif field'lar kontrol ediliyor...")
                            
                            # Farklı field isimlerini kontrol et
                            alt_urls = [
                                result.get("result", {}).get("file_path"),
                                result.get("result", {}).get("file_url"),
                                result.get("data", {}).get("file_path"),
                                result.get("data", {}).get("file_url"),
                                result.get("file_path"),
                                result.get("file_url"),
                            ]
                            
                            for alt_url in alt_urls:
                                if alt_url:
                                    print(f"Alternatif model yolu bulundu: {alt_url}")
                                    return alt_url
                            
                            if "model" in result or "data" in result:
                                # Model data'yı geçici dosyaya kaydet
                                print("Model data bulundu, dosyaya kaydediliyor...")
                                return _save_model_data(result, task_id)
                            else:
                                print(f"Uyarı: Model URL veya data bulunamadı. Yanıt: {result}")
                    
                    elif status in ["failed", "error", "FAILED", "ERROR"]:
                        error_msg = result.get("error") or result.get("message") or result.get("data", {}).get("error") or "Bilinmeyen hata"
                        raise Exception(f"Model oluşturma başarısız: {error_msg}")
                    
                    # "processing", "pending", "running" durumlarında devam et
                    print(f"Task hala işleniyor... Durum: {status}")
                    break  # Başarılı bir yanıt aldık, diğer endpoint'leri deneme
                
            except requests.exceptions.RequestException:
                continue  # Bu endpoint başarısız, diğerini dene
        
        # İlerleme mesajı için (opsiyonel)
        elapsed = int(time.time() - start_time)
        if elapsed % 10 == 0:  # Her 10 saniyede bir
            print(f"Model oluşturuluyor... ({elapsed}s)")
        
        time.sleep(check_interval)
        if elapsed > 30:  # 30 saniye sonra kontrol aralığını artır
            check_interval = 5
    
    raise Exception(f"Model oluşturma zaman aşımına uğradı ({max_wait} saniye)")

def _save_model_data(result: dict, task_id: str) -> str:
    """Model data'yı geçici dosyaya kaydeder"""
    # Bu fonksiyon model data JSON içinde geldiğinde kullanılır
    temp_dir = tempfile.gettempdir()
    temp_file = os.path.join(temp_dir, f"tripo_model_{task_id}.obj")
    
    # Model data'yı dosyaya yaz (format'a göre değişir)
    with open(temp_file, 'w') as f:
        model_data = result.get("model") or result.get("data")
        if isinstance(model_data, str):
            f.write(model_data)
        else:
            import json
            json.dump(model_data, f)
    
    return temp_file

def _download_model(model_url: str, output_format: str) -> str:
    """Model dosyasını indirir ve geçici bir yere kaydeder"""
    
    try:
        response = requests.get(model_url, timeout=120, stream=True)
        response.raise_for_status()
        
        # Geçici dosya oluştur
        temp_dir = tempfile.gettempdir()
        file_extension = output_format.lower()
        temp_file = os.path.join(temp_dir, f"tripo_model_{int(time.time())}.{file_extension}")
        
        total_size = 0
        with open(temp_file, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)
                    total_size += len(chunk)
        
        # Dosya çok küçükse hata olabilir
        if total_size < 100:  # 100 byte'dan küçükse muhtemelen hata mesajı
            with open(temp_file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
                if 'error' in content.lower() or 'not found' in content.lower():
                    raise Exception(f"Model dosyası bulunamadı: {content[:200]}")
        
        return temp_file
        
    except requests.exceptions.RequestException as e:
        raise Exception(f"Model indirme hatası: {str(e)}")

