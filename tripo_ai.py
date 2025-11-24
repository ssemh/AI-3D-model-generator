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

def _wait_for_completion(api_key: str, task_id: str, max_wait: int = 900) -> Optional[str]:
    """Task'ın tamamlanmasını bekler ve model URL'sini döndürür"""
    
    headers = {
        "Authorization": f"Bearer {api_key}"
    }
    
    start_time = time.time()
    check_interval = 5  # 5 saniyede bir kontrol et
    
    # Tripo AI v2 API - task durumu kontrol endpoint'leri
    endpoints = [
        f"https://api.tripo3d.ai/v2/openapi/task/{task_id}",  # Doğru endpoint
        f"https://api.tripo3d.ai/v1/tasks/{task_id}",
        f"https://api.tripo3d.ai/v1/generate/{task_id}",
    ]
    
    last_status = None
    last_result = None
    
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
                    last_result = result
                    
                    # Debug: Tüm yanıtı yazdır (her zaman - sorun tespiti için)
                    elapsed = int(time.time() - start_time)
                    if elapsed == 0 or elapsed % 20 == 0:
                        print(f"\n📊 Task durumu yanıtı (tam) - {elapsed}s:")
                        print(json.dumps(result, indent=2))
                    
                    # Farklı status field isimlerini kontrol et - önce basit field'ları dene
                    status = (result.get("status") or 
                             result.get("state") or 
                             result.get("task_status") or
                             result.get("taskState") or
                             result.get("Status") or
                             result.get("State"))
                    
                    # Eğer üst seviyede yoksa, nested field'ları kontrol et
                    if not status:
                        # data içinde
                        if "data" in result and isinstance(result["data"], dict):
                            status = (result["data"].get("status") or 
                                     result["data"].get("state") or
                                     result["data"].get("task_status"))
                        
                        # result içinde
                        if not status and "result" in result and isinstance(result["result"], dict):
                            status = (result["result"].get("status") or 
                                     result["result"].get("state") or
                                     result["result"].get("task_status"))
                        
                        # task içinde
                        if not status and "task" in result and isinstance(result["task"], dict):
                            status = (result["task"].get("status") or 
                                     result["task"].get("state"))
                    
                    # Hala bulunamazsa, tüm yanıtı string olarak kontrol et
                    if not status:
                        result_str = json.dumps(result).lower()
                        if "success" in result_str:
                            status = "success"
                            print("✅ 'success' string'i yanıtta bulundu!")
                        elif "completed" in result_str:
                            status = "completed"
                        elif "failed" in result_str:
                            status = "failed"
                    
                    # Status değerini normalize et (büyük/küçük harf duyarsız)
                    if status:
                        status_lower = str(status).lower().strip()
                    else:
                        status_lower = None
                    
                    if status != last_status:
                        print(f"🔄 Task durumu değişti: {last_status} -> {status}")
                        last_status = status
                    
                    # Tamamlanmış durumları kontrol et - "success" öncelikli
                    completed_statuses = ["success", "completed", "done", "finished", "ready", "succeeded"]
                    is_completed = False
                    
                    if status:
                        status_str = str(status).lower().strip()
                        is_completed = (status_str in [s.lower() for s in completed_statuses] or 
                                       status in ["SUCCESS", "COMPLETED", "DONE", "FINISHED", "READY", "SUCCEEDED"])
                    
                    # Eğer status bulunamadıysa ama yanıtta "success" varsa, tamamlanmış say
                    if not status and "success" in json.dumps(result).lower():
                        is_completed = True
                        status = "success"
                        print("✅ Status bulunamadı ama yanıtta 'success' var, tamamlanmış sayılıyor")
                    
                    if is_completed:
                        print(f"✅✅✅ TASK TAMAMLANDI! Status: {status}")
                        # Farklı URL field isimlerini kontrol et
                        model_url = (result.get("model_url") or 
                                   result.get("download_url") or 
                                   result.get("file_url") or
                                   result.get("result_url") or
                                   result.get("data", {}).get("model_url") or
                                   result.get("data", {}).get("download_url") or
                                   result.get("result", {}).get("model_url") or
                                   result.get("result", {}).get("file_url") or
                                   result.get("result", {}).get("file_path"))
                        
                        if model_url:
                            print(f"✅ Model URL/Path bulundu: {model_url}")
                            # URL formatını kontrol et
                            if isinstance(model_url, str):
                                # URL veya dosya yolu olabilir, her ikisini de destekle
                                return model_url
                            else:
                                print(f"⚠️ Model URL beklenmeyen format: {type(model_url)}")
                                print(f"   Değer: {model_url}")
                        
                        # Model URL yoksa, result içinde model data olabilir
                        print("🔍 Model URL bulunamadı, result içeriğini kontrol ediliyor...")
                        print(f"   Result keys: {list(result.keys())}")
                        
                        # Tüm nested field'ları kontrol et - daha agresif arama
                        def find_url_in_dict(d, depth=0, path=""):
                            """Recursive olarak URL field'ını bul"""
                            if depth > 5:  # Daha derin arama
                                return None
                            if isinstance(d, dict):
                                # URL içeren field'ları kontrol et
                                for key, value in d.items():
                                    key_lower = key.lower()
                                    # URL içeren tüm field'ları kontrol et
                                    if any(url_word in key_lower for url_word in ["url", "path", "file", "download", "model", "link", "href", "src"]):
                                        if isinstance(value, str) and value.strip():
                                            # HTTP URL veya dosya yolu kontrolü
                                            if (value.startswith(("http://", "https://")) or 
                                                value.endswith((".obj", ".glb", ".stl", ".fbx", ".zip")) or
                                                "/" in value or "\\" in value):
                                                print(f"   ✅ URL bulundu: {path}.{key} = {value[:100]}")
                                                return value
                                    # Nested dict'lerde ara
                                    if isinstance(value, (dict, list)):
                                        found = find_url_in_dict(value, depth+1, f"{path}.{key}" if path else key)
                                        if found:
                                            return found
                            elif isinstance(d, list):
                                for i, item in enumerate(d):
                                    if isinstance(item, (dict, list)):
                                        found = find_url_in_dict(item, depth+1, f"{path}[{i}]")
                                        if found:
                                            return found
                            return None
                        
                        print("🔍 Recursive URL araması başlatılıyor...")
                        found_url = find_url_in_dict(result)
                        if found_url:
                            print(f"✅✅✅ Recursive arama ile URL bulundu: {found_url}")
                            return found_url
                        else:
                            print("❌ Recursive aramada URL bulunamadı")
                        
                        if "result" in result:
                            print(f"   Result içeriği: {list(result['result'].keys()) if isinstance(result['result'], dict) else type(result['result'])}")
                        if "data" in result:
                            print(f"   Data içeriği: {list(result['data'].keys()) if isinstance(result['data'], dict) else type(result['data'])}")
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
                    processing_statuses = ["processing", "pending", "running", "in_progress", "queued", "waiting"]
                    if status_lower in [s.lower() for s in processing_statuses] or status in ["PROCESSING", "PENDING", "RUNNING"]:
                        elapsed = int(time.time() - start_time)
                        if elapsed % 15 == 0:  # Her 15 saniyede bir durum yazdır
                            print(f"⏳ Task hala işleniyor... Durum: {status} ({elapsed}s)")
                        break  # Başarılı bir yanıt aldık, diğer endpoint'leri deneme
                    else:
                        # Bilinmeyen durum
                        elapsed = int(time.time() - start_time)
                        print(f"⚠️ Bilinmeyen task durumu: {status} (Yanıt: {result})")
                        if elapsed % 30 == 0:  # Her 30 saniyede bir tekrar dene
                            break
                
            except requests.exceptions.RequestException as e:
                print(f"⚠️ Endpoint hatası {endpoint}: {str(e)}")
                continue  # Bu endpoint başarısız, diğerini dene
        
        # İlerleme mesajı
        elapsed = int(time.time() - start_time)
        if elapsed % 30 == 0:  # Her 30 saniyede bir
            print(f"⏱️ Model oluşturuluyor... ({elapsed}/{max_wait}s)")
        
        time.sleep(check_interval)
    
    # Zaman aşımı - son durumu göster
    print(f"\n❌ Zaman aşımı! Son durum:")
    if last_result:
        print(json.dumps(last_result, indent=2)[:500])
    print(f"💡 İpucu: Tripo AI sitesinde model başarılı görünüyorsa, task_id ile manuel kontrol edin:")
    print(f"   Task ID: {task_id}")
    print(f"   Endpoint: https://api.tripo3d.ai/v2/openapi/task/{task_id}")
    
    raise Exception(f"Model oluşturma zaman aşımına uğradı ({max_wait} saniye). Task ID: {task_id}. Tripo AI sitesinde kontrol edin.")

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
        print(f"📥 Model indiriliyor: {model_url}")
        response = requests.get(model_url, timeout=120, stream=True)
        response.raise_for_status()
        
        # Content-Type kontrolü
        content_type = response.headers.get('Content-Type', '')
        print(f"📋 Content-Type: {content_type}")
        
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
        
        print(f"📦 İndirilen dosya boyutu: {total_size} byte ({total_size/1024:.2f} KB)")
        
        # Dosya çok küçükse hata olabilir
        if total_size < 100:  # 100 byte'dan küçükse muhtemelen hata mesajı
            with open(temp_file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
                print(f"⚠️ Dosya içeriği (ilk 500 karakter): {content[:500]}")
                if 'error' in content.lower() or 'not found' in content.lower():
                    raise Exception(f"Model dosyası bulunamadı: {content[:200]}")
                else:
                    raise Exception(f"Model dosyası çok küçük ({total_size} byte). Muhtemelen boş veya hatalı.")
        
        # Dosya boyutunu kontrol et (OBJ dosyaları genellikle en az birkaç KB olmalı)
        if total_size < 1024:  # 1 KB'dan küçükse şüpheli
            print(f"⚠️ UYARI: Dosya boyutu çok küçük ({total_size} byte). Model eksik olabilir.")
            # Dosya içeriğini kontrol et
            with open(temp_file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read(1000)  # İlk 1000 karakteri oku
                if not content.strip() or len(content.strip()) < 10:
                    raise Exception(f"Model dosyası boş görünüyor. Dosya boyutu: {total_size} byte")
        
        print(f"✅ Model başarıyla indirildi: {temp_file}")
        return temp_file
        
    except requests.exceptions.RequestException as e:
        raise Exception(f"Model indirme hatası: {str(e)}")

