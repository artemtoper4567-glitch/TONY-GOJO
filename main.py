import customtkinter as ctk
import requests
import threading
import urllib.parse
import os
import subprocess
import sys
import io
import numpy as np
import sounddevice as sd
from scipy.io.wavfile import write
import speech_recognition as sr
from PIL import Image, ImageDraw
from io import BytesIO

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

TEXT_API = "https://" + "text.pollinations.ai/"
MEDIA_API = "https://" + "image.pollinations.ai/prompt/"

def create_vector_icon(kind, size=22, color="#FFFFFF"):
    s = size * 4
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    w = max(4, s // 11)
    if kind == "send":
        d.polygon([(s*0.2, s*0.18), (s*0.86, s*0.5), (s*0.2, s*0.82), (s*0.34, s*0.5)], fill=color)
    elif kind == "mic":
        d.rounded_rectangle([s*0.36, s*0.14, s*0.64, s*0.56], radius=s*0.14, fill=color)
        d.arc([s*0.24, s*0.26, s*0.76, s*0.70], start=0, end=180, fill=color, width=w)
        d.line([(s*0.5, s*0.70), (s*0.5, s*0.86)], fill=color, width=w)
        d.line([(s*0.34, s*0.86), (s*0.66, s*0.86)], fill=color, width=w)
    elif kind == "stop":
        d.rounded_rectangle([s*0.24, s*0.24, s*0.76, s*0.76], radius=s*0.1, fill=color)
    elif kind == "trash":
        d.line([(s*0.22, s*0.28), (s*0.78, s*0.28)], fill=color, width=w)
        d.rounded_rectangle([s*0.38, s*0.16, s*0.62, s*0.28], radius=3, outline=color, width=w)
        d.polygon([(s*0.28, s*0.28), (s*0.72, s*0.28), (s*0.66, s*0.84), (s*0.34, s*0.84)], outline=color, width=w)
    elif kind == "logo":
        d.ellipse([s*0.12, s*0.12, s*0.88, s*0.88], outline=color, width=w)
        d.rounded_rectangle([s*0.34, s*0.34, s*0.66, s*0.66], radius=6, outline=color, width=w)
        d.ellipse([s*0.44, s*0.44, s*0.56, s*0.56], fill=color)
    img = img.resize((size, size), Image.Resampling.LANCZOS)
    return ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))

class TonyAIApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("TONY AI — Голосовой Сверхразум")
        self.geometry("940x720")
        try:
            base_path = getattr(sys, '_MEIPASS', os.path.abspath("."))
            self.iconbitmap(os.path.join(base_path, "icon.ico"))
        except Exception:
            pass
        self.chat_history = []
        self.is_recording = False
        self.audio_frames = []
        self.sample_rate = 16000
        self.ico_logo = create_vector_icon("logo", 26, "#3b8ed0")
        self.ico_send = create_vector_icon("send", 20, "#FFFFFF")
        self.ico_mic = create_vector_icon("mic", 20, "#FFFFFF")
        self.ico_stop = create_vector_icon("stop", 18, "#FFFFFF")
        self.ico_trash = create_vector_icon("trash", 18, "#CCCCCC")
        self.header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.header_frame.pack(pady=(14, 6), padx=22, fill="x")
        self.header = ctk.CTkLabel(self.header_frame, text="  TONY AI", image=self.ico_logo, compound="left", font=("Segoe UI", 22, "bold"))
        self.header.pack(side="left")
        self.clear_btn = ctk.CTkButton(self.header_frame, text="Очистить", image=self.ico_trash, compound="left", width=115, height=34, corner_radius=10, fg_color="#2b2b2b", hover_color="#3a3a3a", font=("Segoe UI", 13), command=self.clear_memory)
        self.clear_btn.pack(side="right")
        self.chat_box = ctk.CTkTextbox(self, width=900, height=530, corner_radius=12, font=("Segoe UI", 14), wrap="word")
        self.chat_box.pack(pady=8, padx=22, fill="both", expand=True)
        self.chat_box.insert("end", "Система TONY AI активна.\n• Нажми иконку микрофона для голосового ввода.\n• Начни запрос со слова «Нарисуй...» для генерации HD-изображений.\n• Начни запрос со слова «Видео...» для создания видеороликов.\n\n" + "─" * 75 + "\n\n")
        self.chat_box.configure(state="disabled")
        self.input_frame = ctk.CTkFrame(self, corner_radius=14)
        self.input_frame.pack(pady=(6, 16), padx=22, fill="x")
        self.mic_btn = ctk.CTkButton(self.input_frame, text="", image=self.ico_mic, width=44, height=44, corner_radius=12, fg_color="#2b2b2b", hover_color="#3d3d3d", command=self.toggle_recording)
        self.mic_btn.pack(side="left", padx=(10, 6), pady=10)
        self.entry = ctk.CTkEntry(self.input_frame, placeholder_text="Введите сообщение для Tony...", height=44, border_width=0, fg_color="transparent", font=("Segoe UI", 14))
        self.entry.pack(side="left", fill="x", expand=True, padx=6, pady=10)
        self.entry.bind("<Return>", lambda event: self.send_message())
        self.send_btn = ctk.CTkButton(self.input_frame, text="", image=self.ico_send, width=48, height=44, corner_radius=12, fg_color="#1f6aa5", hover_color="#144870", command=self.send_message)
        self.send_btn.pack(side="right", padx=(6, 10), pady=10)
          def get_unique_filename(self, base_name, ext):
        counter = 1
        while True:
            filename = f"{base_name}_{counter}.{ext}"
            if not os.path.exists(filename):
                return filename
            counter += 1

    def clear_memory(self):
        self.chat_history = []
        self.chat_box.configure(state="normal")
        self.chat_box.delete("1.0", "end")
        self.chat_box.insert("end", "История диалога очищена.\n\n" + "─" * 75 + "\n\n")
        self.chat_box.configure(state="disabled")

    def append_text(self, sender, text):
        self.chat_box.configure(state="normal")
        self.chat_box.insert("end", f"[{sender}]\n{text}\n\n{'─' * 75}\n\n")
        self.chat_box.see("end")
        self.chat_box.configure(state="disabled")

    def open_file(self, filepath):
        try:
            if sys.platform.startswith('win'):
                os.startfile(filepath)
            elif sys.platform.startswith('darwin'):
                subprocess.call(('open', filepath))
            else:
                subprocess.call(('xdg-open', filepath))
        except Exception:
            pass

    def toggle_recording(self):
        if not self.is_recording:
            self.is_recording = True
            self.audio_frames = []
            self.mic_btn.configure(image=self.ico_stop, fg_color="#c93b3b", hover_color="#992929")
            self.entry.delete(0, "end")
            self.entry.insert(0, "Запись голоса... Нажмите квадрат для отправки")
            threading.Thread(target=self.record_audio, daemon=True).start()
        else:
            self.is_recording = False
            self.mic_btn.configure(state="disabled", fg_color="#444444")

    def record_audio(self):
        try:
            def callback(indata, frames, time, status):
                if self.is_recording:
                    self.audio_frames.append(indata.copy())
            with sd.InputStream(samplerate=self.sample_rate, channels=1, dtype='int16', callback=callback):
                while self.is_recording:
                    sd.sleep(100)
            if not self.audio_frames:
                self.after(0, self.reset_mic_ui, "")
                return
            audio_data = np.concatenate(self.audio_frames, axis=0)
            wav_buffer = io.BytesIO()
            write(wav_buffer, self.sample_rate, audio_data)
            wav_buffer.seek(0)
            recognizer = sr.Recognizer()
            with sr.AudioFile(wav_buffer) as source:
                audio = recognizer.record(source)
            recognized_text = recognizer.recognize_google(audio, language="ru-RU")
            self.after(0, self.on_speech_recognized, recognized_text)
        except sr.UnknownValueError:
            self.after(0, self.append_text, "СИСТЕМА", "Речь не распознана. Попробуйте сказать чётче.")
            self.after(0, self.reset_mic_ui, "")
        except Exception as e:
            self.after(0, self.append_text, "ОШИБКА МИКРОФОНА", f"Проверьте подключение микрофона.\nДетали: {e}")
            self.after(0, self.reset_mic_ui, "")

    def reset_mic_ui(self, text):
        self.entry.delete(0, "end")
        if text:
            self.entry.insert(0, text)
        self.mic_btn.configure(image=self.ico_mic, state="normal", fg_color="#2b2b2b", hover_color="#3d3d3d")

    def on_speech_recognized(self, text):
        self.reset_mic_ui(text)
        self.send_message()

    def translate_prompt_to_en(self, russian_prompt):
        try:
            payload = {
                "messages": [
                    {"role": "system", "content": "Translate the user's image or video description into a detailed English prompt for AI generation. Output ONLY the English prompt."},
                    {"role": "user", "content": russian_prompt}
                ],
                "model": "openai"
            }
            res = requests.post(TEXT_API, json=payload, timeout=25)
            if res.status_code == 200 and res.text.strip():
                return res.text.strip()
        except Exception:
            pass
        return russian_prompt

    def send_message(self):
        user_text = self.entry.get().strip()
        if not user_text or user_text.startswith("Запись голоса..."):
            return
        self.entry.delete(0, "end")
        self.append_text("ВЫ", user_text)
        self.send_btn.configure(state="disabled", image=self.ico_stop, fg_color="#444444")
        self.mic_btn.configure(state="disabled")
        threading.Thread(target=self.process_ai, args=(user_text,), daemon=True).start()

    def process_ai(self, prompt):
        lower_prompt = prompt.lower()
        try:
            if lower_prompt.startswith(("видео", "сделай видео", "сгенерируй видео", "создай видео", "video")):
                self.after(0, self.append_text, "TONY • VIDEO CORE", "Обработка сцены и рендер видео (30–60 сек)...")
                en_prompt = self.translate_prompt_to_en(prompt)
                encoded_prompt = urllib.parse.quote(en_prompt)
                video_saved = False
                for model_name in ["wan", "seedance"]:
                    vid_url = f"{MEDIA_API}{encoded_prompt}?model={model_name}&width=1280&height=720&nologo=true"
                    response = requests.get(vid_url, timeout=120)
                    content_type = response.headers.get("Content-Type", "")
                    if response.status_code == 200 and ("video" in content_type or len(response.content) > 100000):
                        filename = self.get_unique_filename("tony_video", "mp4")
                        with open(filename, "wb") as f:
                            f.write(response.content)
                        self.after(0, self.append_text, "TONY • VIDEO", f"Видео готово ({model_name.upper()}) и сохранено как '{filename}'.")
                        self.open_file(filename)
                        video_saved = True
                        break
                if not video_saved:
                    self.after(0, self.append_text, "TONY", "Видео-серверы временно перегружены. Повторите запрос через минуту.")
            elif lower_prompt.startswith(("нарисуй", "сгенерируй картинку", "изображение", "фото", "draw", "создай картинку")):
                en_prompt = self.translate_prompt_to_en(prompt)
                encoded_prompt = urllib.parse.quote(en_prompt)
                img_url = f"{MEDIA_API}{encoded_prompt}?model=flux&width=1024&height=1024&nologo=true"
                response = requests.get(img_url, timeout=60)
                if response.status_code == 200:
                    img = Image.open(BytesIO(response.content))
                    filename = self.get_unique_filename("tony_art", "png")
                    img.save(filename)
                    self.after(0, self.append_text, "TONY • VISION", f"Изображение готово и сохранено как '{filename}'.")
                    self.open_file(filename)
                else:
                    self.after(0, self.append_text, "TONY", "Не удалось сгенерировать изображение.")
            else:
                recent_history = self.chat_history[-6:]
                messages_expert = [{"role": "system", "content": "Ты — аналитическое ядро ИИ по имени Тони. Дай точный и глубокий разбор задачи."}] + recent_history + [{"role": "user", "content": prompt}]
                res_expert = requests.post(TEXT_API, json={"messages": messages_expert, "model": "openai"}, timeout=55)
                res1 = res_expert.text.strip()
                messages_master = [
                    {"role": "system", "content": "Тебя зовут Тони (Tony). Ты — единый дружелюбный и сверхмощный ИИ. Улучши и дополни ответ своего внутреннего эксперта, дав пользователю идеальный ответ от имени Тони."},
                    {"role": "user", "content": f"Запрос: {prompt}\n\nЧерновик эксперта:\n{res1}"}
                ]
                res_master = requests.post(TEXT_API, json={"messages": messages_master, "model": "deepseek"}, timeout=55)
                final_answer = res_master.text.strip() if res_master.status_code == 200 and res_master.text.strip() else res1
                self.chat_history.append({"role": "user", "content": prompt})
                self.chat_history.append({"role": "assistant", "content": final_answer})
                self.after(0, self.append_text, "TONY", final_answer)
        except Exception as e:
            self.after(0, self.append_text, "ОШИБКА СВЯЗИ", f"Сбой соединения или таймаут сервера.\nДетали: {e}")
        finally:
            self.after(0, lambda: self.send_btn.configure(state="normal", image=self.ico_send, fg_color="#1f6aa5"))
            self.after(0, lambda: self.mic_btn.configure(state="normal"))

if __name__ == "__main__":
    app = TonyAIApp()
    app.mainloop()
