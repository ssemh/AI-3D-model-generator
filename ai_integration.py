"""
AI entegrasyonu modülü
Yapay zeka servisleri ile iletişim kurar ve 3D model parametreleri üretir
"""

import json
import requests
from typing import Dict, Any, Optional

def generate_model_params(api_key: str, provider: str, prompt: str) -> Dict[str, Any]:
    """
    AI kullanarak 3D model parametrelerini oluşturur
    
    Args:
        api_key: AI servisi API anahtarı
        provider: API sağlayıcı (openai, anthropic, vb.)
        prompt: Kullanıcının model açıklaması
    
    Returns:
        Model parametreleri dictionary'si
    """
    
    if provider == "openai":
        return _generate_with_openai(api_key, prompt)
    elif provider == "anthropic":
        return _generate_with_anthropic(api_key, prompt)
    elif provider == "gemini":
        return _generate_with_gemini(api_key, prompt)
    else:
        # Varsayılan olarak basit bir yapı döndür
        return _generate_simple_params(prompt)

def _generate_with_openai(api_key: str, prompt: str) -> Dict[str, Any]:
    """OpenAI API kullanarak model parametreleri oluşturur"""
    
    system_prompt = """Sen bir 3D model tasarımcısısın. Kullanıcının açıklamasına göre 
    3D yazıcı için uygun bir model tasarla. Şekil, boyutlar, geometri ve yapısal özellikler 
    hakkında detaylı bilgi ver. JSON formatında yanıt ver."""
    
    user_prompt = f"""Aşağıdaki açıklamaya göre 3D yazıcı modeli tasarla:
    {prompt}
    
    JSON formatında şu bilgileri içeren bir yanıt ver:
    - shape_type: (box, cylinder, sphere, custom)
    - dimensions: {{width, height, depth}} (cm cinsinden)
    - geometry: (basit geometrik şekil açıklaması)
    - features: (özel özellikler listesi)
    - complexity: (1-10 arası karmaşıklık seviyesi)
    """
    
    try:
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        
        data = {
            "model": "gpt-4",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            "temperature": 0.7,
            "max_tokens": 1000
        }
        
        response = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers=headers,
            json=data,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            content = result["choices"][0]["message"]["content"]
            
            # JSON'u parse et
            try:
                # JSON bloğunu bul ve parse et
                json_start = content.find("{")
                json_end = content.rfind("}") + 1
                if json_start != -1 and json_end > json_start:
                    json_str = content[json_start:json_end]
                    params = json.loads(json_str)
                    return params
            except json.JSONDecodeError:
                pass
            
            # JSON parse edilemezse, basit parametreler oluştur
            return _parse_text_response(content, prompt)
        else:
            raise Exception(f"API hatası: {response.status_code} - {response.text}")
            
    except requests.exceptions.RequestException as e:
        raise Exception(f"API bağlantı hatası: {str(e)}")

def _generate_with_anthropic(api_key: str, prompt: str) -> Dict[str, Any]:
    """Anthropic Claude API kullanarak model parametreleri oluşturur"""
    
    system_prompt = """Sen bir 3D model tasarımcısısın. Kullanıcının açıklamasına göre 
    3D yazıcı için uygun bir model tasarla."""
    
    try:
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json"
        }
        
        data = {
            "model": "claude-3-sonnet-20240229",
            "max_tokens": 1000,
            "system": system_prompt,
            "messages": [
                {
                    "role": "user",
                    "content": f"Şu açıklamaya göre 3D yazıcı modeli tasarla: {prompt}. JSON formatında shape_type, dimensions, geometry, features ve complexity bilgilerini ver."
                }
            ]
        }
        
        response = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers=headers,
            json=data,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            content = result["content"][0]["text"]
            
            # JSON'u parse et
            try:
                json_start = content.find("{")
                json_end = content.rfind("}") + 1
                if json_start != -1 and json_end > json_start:
                    json_str = content[json_start:json_end]
                    params = json.loads(json_str)
                    return params
            except json.JSONDecodeError:
                pass
            
            return _parse_text_response(content, prompt)
        else:
            raise Exception(f"API hatası: {response.status_code} - {response.text}")
            
    except requests.exceptions.RequestException as e:
        raise Exception(f"API bağlantı hatası: {str(e)}")

def _generate_with_gemini(api_key: str, prompt: str) -> Dict[str, Any]:
    """Google Gemini API kullanarak model parametreleri oluşturur"""
    
    system_instruction = """Sen bir 3D model tasarımcısısın. Kullanıcının açıklamasına göre 
    3D yazıcı için uygun bir model tasarla. Şekil, boyutlar, geometri ve yapısal özellikler 
    hakkında detaylı bilgi ver. JSON formatında yanıt ver."""
    
    user_prompt = f"""Aşağıdaki açıklamaya göre 3D yazıcı modeli tasarla:
    {prompt}
    
    JSON formatında şu bilgileri içeren bir yanıt ver:
    - shape_type: (box, cylinder, sphere, custom)
    - dimensions: {{"width": sayı, "height": sayı, "depth": sayı}} (cm cinsinden)
    - geometry: (basit geometrik şekil açıklaması)
    - features: (özel özellikler listesi)
    - complexity: (1-10 arası karmaşıklık seviyesi)
    
    Sadece JSON formatında yanıt ver, başka açıklama yapma."""
    
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent?key={api_key}"
        
        data = {
            "contents": [{
                "parts": [{
                    "text": f"{system_instruction}\n\n{user_prompt}"
                }]
            }],
            "generationConfig": {
                "temperature": 0.7,
                "maxOutputTokens": 1000,
            }
        }
        
        response = requests.post(
            url,
            json=data,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            content = result["candidates"][0]["content"]["parts"][0]["text"]
            
            # JSON'u parse et
            try:
                # JSON bloğunu bul ve parse et
                json_start = content.find("{")
                json_end = content.rfind("}") + 1
                if json_start != -1 and json_end > json_start:
                    json_str = content[json_start:json_end]
                    params = json.loads(json_str)
                    return params
            except json.JSONDecodeError:
                pass
            
            # JSON parse edilemezse, basit parametreler oluştur
            return _parse_text_response(content, prompt)
        else:
            raise Exception(f"API hatası: {response.status_code} - {response.text}")
            
    except requests.exceptions.RequestException as e:
        raise Exception(f"API bağlantı hatası: {str(e)}")

def _generate_simple_params(prompt: str) -> Dict[str, Any]:
    """Basit parametreler oluşturur (API kullanmadan)"""
    
    # Prompt'a göre basit bir şekil tahmini
    prompt_lower = prompt.lower()
    
    if "küp" in prompt_lower or "kutu" in prompt_lower or "box" in prompt_lower:
        shape_type = "box"
    elif "silindir" in prompt_lower or "cylinder" in prompt_lower or "vazo" in prompt_lower:
        shape_type = "cylinder"
    elif "küre" in prompt_lower or "sphere" in prompt_lower or "top" in prompt_lower:
        shape_type = "sphere"
    else:
        shape_type = "custom"
    
    return {
        "shape_type": shape_type,
        "dimensions": {
            "width": 5.0,
            "height": 5.0,
            "depth": 5.0
        },
        "geometry": "Basit geometrik şekil",
        "features": [],
        "complexity": 3
    }

def _parse_text_response(text: str, original_prompt: str) -> Dict[str, Any]:
    """AI'dan gelen metin yanıtını parse eder"""
    
    # Basit bir parse işlemi
    params = _generate_simple_params(original_prompt)
    
    # Metinden boyut bilgilerini çıkarmaya çalış
    import re
    dimensions = re.findall(r'(\d+\.?\d*)\s*(?:cm|mm|inch)', text)
    if len(dimensions) >= 3:
        try:
            params["dimensions"]["width"] = float(dimensions[0])
            params["dimensions"]["height"] = float(dimensions[1])
            params["dimensions"]["depth"] = float(dimensions[2])
        except (ValueError, IndexError):
            pass
    
    return params

