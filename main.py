import customtkinter as ctk
import threading
import os
import sys
import io
import numpy as np
import sounddevice as sd
from scipy.io.wavfile import write
import speech_recognition as sr
from PIL import Image, ImageDraw
from tony_brain import run_tony_task

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

def create_vector_icon(kind, size=20, color="#FFFFFF"):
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
        self.title("TONY AI — Текст и ИИ-Агент")
        self.geometry("960x740")
        try:
            base_path = getattr(sys, '_MEIPASS', os.path.abspath("."))
            self.iconbitmap(os.path.join(base_path, "icon.ico"))
        except Exception:
            pass
        self.chat_history = []
        self.is_recording = False
        self.audio_frames = []
        self.sample_rate = 16000
        self.current_model = "Тони (Текст)"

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

        self.chat_box = ctk.CTkTextbox(self, width=900, height=520, corner_radius=12, font=("Segoe UI", 14), wrap="word")
        self.chat_box.pack(pady=8, padx=22, fill="both", expand=True)
        self.chat_box.insert("end", "Система TONY AI запущена.\n• Выберите модель прямо в поле ввода: «Тони (Текст)» или «Тони (ИИ-Агент)».\n• Также доступны режимы «Тони (Фото)» и «Тони (Видео)».\n\n" + "─" * 75 + "\n\n")
        self.chat_box.configure(state="disabled")

        self.input_frame = ctk.CTkFrame(self, corner_radius=14)
        self.input_frame.pack(pady=(6, 16), padx=22, fill="x")
        self.mic_btn = ctk.CTkButton(self.input_frame, text="", image=self.ico_mic, width=42, height=42, corner_radius=12, fg_color="#2b2b2b", hover_color="#3d3d3d", command=self.toggle_recording)
        self.mic_btn.pack(side="left", padx=(10, 6), pady=10)

        self.model_menu = ctk.CTkOptionMenu(
            self.input_frame,
            values=["Тони (Текст)", "Тони (ИИ-Агент)", "Тони (Фото)", "Тони (Видео)"],
            command=self.on_model_change,
            width=165,
            height=42,
            corner_radius=10,
            fg_color="#2b2b2b",
            button_color="#363636",
            button_hover_color="#454545",
            font=("Segoe UI", 13, "bold")
        )
        self.model_menu.set("Тони (Текст)")
        self.model_menu.pack(side="left", padx=(0, 8), pady=10)

        self.entry = ctk.CTkEntry(self.input_frame, placeholder_text="Напишите запрос для Тони (Текст)...", height=42, border_width=0, fg_color="transparent", font=("Segoe UI", 14))
        self.entry.pack(side="left", fill="x", expand=True, padx=4, pady=10)
        self.entry.bind("<Return>", lambda event: self.send_message())
        self.send_btn = ctk.CTkButton(self.input_frame, text="", image=self.ico_send, width=46, height=42, corner_radius=12, fg_color="#1f6aa5", hover_color="#144870", command=self.send_message)
        self.send_btn.pack(side="right", padx=(6, 10), pady=10)

    def on_model_change(self, choice):
        self.current_model = choice
        hints = {
            "Тони (Текст)": "Напишите любой вопрос или задачу для Тони (Текст)...",
            "Тони (ИИ-Агент)": "Опишите программу, сайт или файл для Тони (ИИ-Агент)...",
            "Тони (Фото)": "Опишите картинку, которую нужно сгенерировать...",
            "Тони (Видео)": "Опишите сцену для создания видеоролика..."
        }
        self.entry.configure(placeholder_text=hints.get(choice, "Введите сообщение..."))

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

    def send_message(self):
        user_text = self.entry.get().strip()
        if not user_text or user_text.startswith("Запись голоса..."):
            return
        self.entry.delete(0, "end")
        self.append_text(f"ВЫ • {self.current_model}", user_text)
        self.send_btn.configure(state="disabled", image=self.ico_stop, fg_color="#444444")
        self.mic_btn.configure(state="disabled")
        self.model_menu.configure(state="disabled")
        threading.Thread(target=self.worker, args=(user_text, self.current_model), daemon=True).start()

    def worker(self, prompt, model_choice):
        try:
            run_tony_task(prompt, model_choice, self.chat_history, lambda s, t: self.after(0, self.append_text, s, t))
        except Exception as e:
            self.after(0, self.append_text, "ОШИБКА СВЯЗИ", f"Сбой соединения.\nДетали: {e}")
        finally:
            self.after(0, lambda: self.send_btn.configure(state="normal", image=self.ico_send, fg_color="#1f6aa5"))
            self.after(0, lambda: self.mic_btn.configure(state="normal"))
            self.after(0, lambda: self.model_menu.configure(state="normal"))

if __name__ == "__main__":
    app = TonyAIApp()
    app.mainloop()
