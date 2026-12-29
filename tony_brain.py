import requests
import urllib.parse
import os
import subprocess
import sys
import re
from PIL import Image
from io import BytesIO

TEXT_API = "https://" + "text.pollinations.ai/"
MEDIA_API = "https://" + "image.pollinations.ai/prompt/"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) TonyAI/3.0"}

def get_unique_filename(base_name, ext):
    counter = 1
    while True:
        filename = f"{base_name}_{counter}.{ext}"
        if not os.path.exists(filename):
            return filename
        counter += 1

def clean_math_text(text):
    text = text.replace("$", "").replace("\\(", "").replace("\\)", "").replace("\\[", "").replace("\\]", "")
    text = re.sub(r'\\frac\{([^}]+)\}\{([^}]+)\}', r'(\1/\2)', text)
    return text


def open_file(filepath):
    try:
        if sys.platform.startswith('win'):
            os.startfile(filepath)
        elif sys.platform.startswith('darwin'):
            subprocess.call(('open', filepath))
        else:
            subprocess.call(('xdg-open', filepath))
    except Exception:
        pass

def ask_llm_fast(messages, models=("openai", "mistral", "llama")):
    for m in models:
        try:
            res = requests.post(TEXT_API, json={"messages": messages, "model": m}, headers=HEADERS, timeout=22)
            txt = res.text.strip()
            if res.status_code == 200 and txt and not txt.startswith("<!DOCTYPE"):
                return txt
        except Exception:
            continue
    try:
        last_user = messages[-1]["content"]
        encoded = urllib.parse.quote("Отвечай на русском языке простым текстом: " + last_user)
        res = requests.get(f"{TEXT_API}{encoded}", headers=HEADERS, timeout=22)
        txt = res.text.strip()
        if res.status_code == 200 and txt and not txt.startswith("<!DOCTYPE"):
            return txt
    except Exception:
        pass
    return ""

def translate_prompt_to_en(russian_prompt):
    res = ask_llm_fast([
        {"role": "system", "content": "Translate to a detailed English prompt for AI image/video generation. Output ONLY English text."},
        {"role": "user", "content": russian_prompt}
    ])
    return res if res else russian_prompt

def run_tony_task(prompt, model_choice, chat_history, log_callback):
    if model_choice == "Тони (Видео)":
        log_callback("ТОНИ • ВИДЕО", "Рендер видеоролика (30–60 сек)...")
        en_prompt = translate_prompt_to_en(prompt)
        encoded_prompt = urllib.parse.quote(en_prompt)
        for model_name in ["wan", "seedance"]:
            vid_url = f"{MEDIA_API}{encoded_prompt}?model={model_name}&width=1280&height=720&nologo=true"
            response = requests.get(vid_url, headers=HEADERS, timeout=110)
            content_type = response.headers.get("Content-Type", "")
            if response.status_code == 200 and ("video" in content_type or len(response.content) > 100000):
                filename = get_unique_filename("tony_video", "mp4")
                with open(filename, "wb") as f:
                    f.write(response.content)
                log_callback("ТОНИ • ВИДЕО", f"Видео готово ({model_name.upper()}) и сохранено: '{filename}'.")
                open_file(filename)
                return
        log_callback("ТОНИ • ВИДЕО", "Серверы видео сейчас перегружены. Попробуйте через минуту.")

    elif model_choice == "Тони (Фото)":
        en_prompt = translate_prompt_to_en(prompt)
        encoded_prompt = urllib.parse.quote(en_prompt)
        img_url = f"{MEDIA_API}{encoded_prompt}?model=flux&width=1024&height=1024&nologo=true"
        response = requests.get(img_url, headers=HEADERS, timeout=50)
        if response.status_code == 200 and len(response.content) > 5000:
            img = Image.open(BytesIO(response.content))
            filename = get_unique_filename("tony_art", "png")
            img.save(filename)
            log_callback("ТОНИ • ФОТО", f"Картинка готова и сохранена: '{filename}'.")
            open_file(filename)
        else:
            log_callback("ТОНИ • ФОТО", "Не удалось сгенерировать изображение.")

    elif model_choice == "Тони (ИИ-Агент)":
        log_callback("ТОНИ • ИИ-АГЕНТ", "Проектирую решение и создаю файл на вашем ПК...")
        agent_sys = (
            "Ты автономный ИИ-Агент Тони. Создавай готовые рабочие файлы для пользователя. "
            "Для сайта пиши полный HTML/CSS/JS код в одном файле. Для программы или браузера пиши полный код на Python. "
            "В конце обязательно выдай итоговый код внутри блока ```html ... ```, ```python ... ``` или ```txt ... ```."
        )
        result = ask_llm_fast([
            {"role": "system", "content": agent_sys},
            {"role": "user", "content": prompt}
        ], models=("deepseek", "openai", "mistral"))

        if not result:
            log_callback("ТОНИ • ИИ-АГЕНТ", "Не удалось связаться с сервером Агента.")
            return

        code_match = re.search(r'```(html|python|py|js|css|txt)?\s*\n(.*?)```', result, re.DOTALL | re.IGNORECASE)
        if code_match:
            lang = (code_match.group(1) or "txt").lower()
            content = code_match.group(2).strip()
            ext_map = {"html": "html", "python": "py", "py": "py", "js": "js", "css": "css"}
            ext = ext_map.get(lang, "txt")
            filename = get_unique_filename("tony_agent_work", ext)
            with open(filename, "w", encoding="utf-8") as f:
                f.write(content)
            clean_report = clean_math_text(result)
            log_callback(f"ТОНИ • ИИ-АГЕНТ ({filename})", f"Файл '{filename}' успешно создан и открыт!\n\n{clean_report}")
            open_file(filename)
        else:
            filename = get_unique_filename("tony_agent_doc", "txt")
            clean_report = clean_math_text(result)
            with open(filename, "w", encoding="utf-8") as f:
                f.write(clean_report)
            log_callback(f"ТОНИ • ИИ-АГЕНТ ({filename})", f"Документ '{filename}' сохранён!\n\n{clean_report}")
            open_file(filename)

    else:
        recent_history = chat_history[-6:]
        sys_prompt = "Тебя зовут Тони (Tony). Ты быстрый текстовый ИИ-помощник. Отвечай на русском языке чётко и понятно. НИКОГДА не используй LaTeX, знаки доллара $ или \\frac — пиши все формулы обычным текстом."
        messages = [{"role": "system", "content": sys_prompt}] + recent_history + [{"role": "user", "content": prompt}]
        answer = ask_llm_fast(messages, models=("openai", "mistral", "llama"))
        if answer:
            clean_ans = clean_math_text(answer)
            chat_history.append({"role": "user", "content": prompt})
            chat_history.append({"role": "assistant", "content": clean_ans})
            log_callback("ТОНИ • ТЕКСТ", clean_ans)
        else:
            log_callback("ТОНИ • СЕТЬ", "Серверы бесплатного шлюза временно недоступны или замедлены провайдером.")
