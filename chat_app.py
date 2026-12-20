import tkinter as tk
from tkinter import messagebox
import json
import os
import hashlib

MASTER_INVITE_PASSWORD = "openchat"  
DATA_FILE = "chat_data.json"

BG_MAIN = "#D6E6F2"       
BG_PANEL = "#B9D7EA"     
ACCENT_PURPLE = "#6A5ACD" 
DARK_PURPLE = "#483D8B"   
TEXT_LIGHT = "#FFFFFF"    
INPUT_BG = "#F7FBFC"     


class PrivateChatApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Private Pastel Chat")
        self.root.geometry("500x600")
        self.root.configure(bg=BG_MAIN)

        self.current_user = None
        self.data = self.load_data()

        self.show_login_screen()

    def load_data(self):
        if not os.path.exists(DATA_FILE):
            return {"users": {}, "messages": []}
        with open(DATA_FILE, "r") as f:
            return json.load(f)

    def save_data(self):
        with open(DATA_FILE, "w") as f:
            json.dump(self.data, f, indent=4)

    def hash_password(self, password):
        return hashlib.sha256(password.encode()).hexdigest()

    def clear_screen(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def show_login_screen(self):
        self.clear_screen()

        frame = tk.Frame(self.root, bg=BG_MAIN)
        frame.pack(expand=True)

        tk.Label(frame, text="Welcome Back", font=("Helvetica", 22, "bold"), bg=BG_MAIN, fg=DARK_PURPLE).pack(pady=15)

        tk.Label(frame, text="Username:", font=("Helvetica", 12), bg=BG_MAIN, fg=DARK_PURPLE).pack(anchor="w")
        self.login_user_entry = tk.Entry(frame, font=("Helvetica", 12), bg=INPUT_BG, fg=DARK_PURPLE, width=25)
        self.login_user_entry.pack(pady=5)

        tk.Label(frame, text="Your Password:", font=("Helvetica", 12), bg=BG_MAIN, fg=DARK_PURPLE).pack(anchor="w")
        self.login_pass_entry = tk.Entry(frame, font=("Helvetica", 12), bg=INPUT_BG, fg=DARK_PURPLE, show="*", width=25)
        self.login_pass_entry.pack(pady=5)

        tk.Button(
            frame, text="Log In", font=("Helvetica", 12, "bold"),
            bg=ACCENT_PURPLE, fg=TEXT_LIGHT, width=20, bd=0, pady=8,
            command=self.handle_login
        ).pack(pady=15)

        tk.Button(
            frame, text="Have an Invite Code? Create Account", font=("Helvetica", 10, "underline"),
            bg=BG_MAIN, fg=DARK_PURPLE, bd=0,
            command=self.show_register_screen
        ).pack()

    def handle_login(self):
        username = self.login_user_entry.get().strip()
        password = self.login_pass_entry.get()

        users = self.data["users"]
        if username in users and users[username] == self.hash_password(password):
            self.current_user = username
            self.show_chat_screen()
        else:
            messagebox.showerror("Error", "Invalid username or password.")

    def show_register_screen(self):
        self.clear_screen()

        frame = tk.Frame(self.root, bg=BG_MAIN)
        frame.pack(expand=True)

        tk.Label(frame, text="Create Account", font=("Helvetica", 22, "bold"), bg=BG_MAIN, fg=DARK_PURPLE).pack(pady=15)

        tk.Label(frame, text="Secret Invite Password:", font=("Helvetica", 12, "bold"), bg=BG_MAIN, fg=ACCENT_PURPLE).pack(anchor="w")
        self.invite_entry = tk.Entry(frame, font=("Helvetica", 12), bg=INPUT_BG, fg=DARK_PURPLE, show="*", width=25)
        self.invite_entry.pack(pady=5)

        tk.Label(frame, text="Choose Username:", font=("Helvetica", 12), bg=BG_MAIN, fg=DARK_PURPLE).pack(anchor="w")
        self.reg_user_entry = tk.Entry(frame, font=("Helvetica", 12), bg=INPUT_BG, fg=DARK_PURPLE, width=25)
        self.reg_user_entry.pack(pady=5)

        tk.Label(frame, text="Create Your Password:", font=("Helvetica", 12), bg=BG_MAIN, fg=DARK_PURPLE).pack(anchor="w")
        self.reg_pass_entry = tk.Entry(frame, font=("Helvetica", 12), bg=INPUT_BG, fg=DARK_PURPLE, show="*", width=25)
        self.reg_pass_entry.pack(pady=5)

        tk.Button(
            frame, text="Register", font=("Helvetica", 12, "bold"),
            bg=ACCENT_PURPLE, fg=TEXT_LIGHT, width=20, bd=0, pady=8,
            command=self.handle_register
        ).pack(pady=15)

        tk.Button(
            frame, text="Back to Login", font=("Helvetica", 10, "underline"),
            bg=BG_MAIN, fg=DARK_PURPLE, bd=0,
            command=self.show_login_screen
        ).pack()

    def handle_register(self):
        invite_code = self.invite_entry.get()
        username = self.reg_user_entry.get().strip()
        password = self.reg_pass_entry.get()

        if invite_code != MASTER_INVITE_PASSWORD:
            messagebox.showerror("Access Denied", "Incorrect secret invite password!")
            return

        if not username or not password:
            messagebox.showwarning("Missing Info", "Please fill in all fields.")
            return

        if username in self.data["users"]:
            messagebox.showwarning("Taken", "That username already exists.")
            return

        self.data["users"][username] = self.hash_password(password)
        self.save_data()
        messagebox.showinfo("Success", "Account created! You can now log in.")
        self.show_login_screen()

    def show_chat_screen(self):
        self.clear_screen()

        header = tk.Frame(self.root, bg=ACCENT_PURPLE, pady=10, padx=15)
        header.pack(fill="x")

        tk.Label(header, text=f"Logged in as: {self.current_user}", font=("Helvetica", 12, "bold"), bg=ACCENT_PURPLE, fg=TEXT_LIGHT).pack(side="left")
        tk.Button(header, text="Log Out", font=("Helvetica", 10), bg=DARK_PURPLE, fg=TEXT_LIGHT, bd=0, padx=10, command=self.logout).pack(side="right")

        chat_frame = tk.Frame(self.root, bg=BG_MAIN, padx=15, pady=10)
        chat_frame.pack(fill="both", expand=True)

        self.chat_display = tk.Text(
            chat_frame, font=("Helvetica", 11), bg=INPUT_BG, fg=DARK_PURPLE,
            state="disabled", wrap="word", bd=0, padx=10, pady=10
        )
        self.chat_display.pack(fill="both", expand=True)

        input_frame = tk.Frame(self.root, bg=BG_PANEL, pady=10, padx=15)
        input_frame.pack(fill="x")

        self.msg_entry = tk.Entry(input_frame, font=("Helvetica", 12), bg=INPUT_BG, fg=DARK_PURPLE, bd=0)
        self.msg_entry.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 10))
        self.msg_entry.bind("<Return>", lambda event: self.send_message())

        tk.Button(
            input_frame, text="Send", font=("Helvetica", 11, "bold"),
            bg=ACCENT_PURPLE, fg=TEXT_LIGHT, bd=0, padx=15, pady=6,
            command=self.send_message
        ).pack(side="right")

        self.refresh_messages()

    def send_message(self):
        text = self.msg_entry.get().strip()
        if not text:
            return

        self.data["messages"].append({
            "sender": self.current_user,
            "text": text
        })
        self.save_data()
        self.msg_entry.delete(0, "end")
        self.refresh_messages()

    def refresh_messages(self):
        self.data = self.load_data()

        self.chat_display.config(state="normal")
        self.chat_display.delete(1.0, "end")

        for msg in self.data["messages"]:
            sender = msg["sender"]
            text = msg["text"]
            self.chat_display.insert("end", f"{sender}: ", "bold")
            self.chat_display.insert("end", f"{text}\n\n")

        self.chat_display.tag_configure("bold", font=("Helvetica", 11, "bold"), foreground=ACCENT_PURPLE)
        self.chat_display.config(state="disabled")
        self.chat_display.see("end")

        if self.current_user:
            self.root.after(2000, self.refresh_messages)

    def logout(self):
        self.current_user = None
        self.show_login_screen()

if __name__ == "__main__":
    root = tk.Tk()
    app = PrivateChatApp(root)
    root.mainloop()