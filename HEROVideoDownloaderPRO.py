import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
import threading
import os
import sys
import shutil

# --- Imports for License & HWID System ---
import hmac
import hashlib
import datetime
import platform
import uuid

# --- Attempt importing required external libraries ---
try:
    import yt_dlp
    import requests 
except ImportError:
    temp_root = tk.Tk()
    temp_root.withdraw()
    messagebox.showerror("Missing Library", "Please install required libraries first.\nOpen CMD and run: pip install yt-dlp requests")
    sys.exit(1)

# Ensure CustomTkinter utilizes system styling and a specific color scheme
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

# ================= APP VERSION & UPDATE CONFIG =================
APP_VERSION = "1.0.0" 
UPDATE_INFO_URL = "https://raw.githubusercontent.com/YourUsername/YourRepo/main/update_info.json"

# ================= LICENSE & HWID SYSTEM LOGIC =================
SECRET_KEY = b"HERO_VIDEO_DOWNLOADER_PRO_SECURE_GUARD_2026"
LICENSE_FILE = "license.key"

def get_hardware_id():
    mac = str(uuid.getnode())
    hostname = platform.node()
    unique_string = mac + hostname
    hwid = hashlib.sha256(unique_string.encode('utf-8')).hexdigest()[:16].upper()
    return hwid

def verify_license_key(key_str):
    try:
        # លុបសញ្ញា "-" ចេញ
        clean_key = key_str.replace("-", "").lower()
        if len(clean_key) <= 8:
            return False, "Invalid Key Format!", None
            
        # បំបែក Payload និង Signature (៨ ខ្ទង់ចុងក្រោយ)
        payload_hex = clean_key[:-8]
        signature_received = clean_key[-8:]
        
        # បំប្លែង Payload ពី Hex មកជា String វិញ
        payload_raw = bytes.fromhex(payload_hex).decode('utf-8')
        parts = payload_raw.split('|')
        
        if len(parts) != 3:
            return False, "Invalid Key Format!", None
            
        username, exp_str, key_hwid = parts
        
        # ផ្ទៀងផ្ទាត់ Signature
        expected_sig = hmac.new(SECRET_KEY, payload_raw.encode('utf-8'), hashlib.sha256).hexdigest()[:8]
        if hmac.compare_digest(signature_received, expected_sig):
            # ពិនិត្យ HWID
            current_hwid = get_hardware_id()
            if key_hwid != current_hwid:
                return False, "Hardware ID mismatch!\nThis License Key belongs to another computer.", None

            # ពិនិត្យថ្ងៃផុតកំណត់
            exp_date = datetime.datetime.strptime(exp_str, "%Y%m%d").date()
            current_date = datetime.datetime.now().date()
            
            if current_date <= exp_date:
                data = {
                    "user": username,
                    "exp": exp_date.strftime("%Y-%m-%d"),
                    "hwid": key_hwid
                }
                return True, f"Activated for {username}.\nValid until {data['exp']}", data
            else:
                return False, "License Expired! Please contact the developer.", None
                
        return False, "Invalid License Key!", None
    except Exception:
        return False, "Invalid Key Format!", None

def check_saved_license():
    if os.path.exists(LICENSE_FILE):
        try:
            with open(LICENSE_FILE, "r") as f:
                key = f.read().strip()
            valid, msg, data = verify_license_key(key)
            return valid, key, data
        except Exception:
            return False, "", None
    return False, "", None

class LicenseVerificationApp(ctk.CTk):
    def __init__(self, on_success_callback):
        super().__init__()
        self.on_success = on_success_callback
        self.current_hwid = get_hardware_id()
        
        self.title("HERO VIDEO DOWNLOADER PRO - Activation")
        self.geometry("550x380")
        self.eval('tk::PlaceWindow . center')
        
        ctk.CTkLabel(self, text="🔒 Software Activation Required", font=("Arial", 18, "bold")).pack(pady=(20, 10))
        
        hwid_frame = ctk.CTkFrame(self)
        hwid_frame.pack(pady=10, padx=20, fill="x")
        ctk.CTkLabel(hwid_frame, text="Your Hardware ID:", font=("Arial", 12)).pack(pady=(10, 0))
        
        self.lbl_hwid = ctk.CTkLabel(hwid_frame, text=self.current_hwid, font=("Courier", 16, "bold"), text_color="#ff9800")
        self.lbl_hwid.pack(pady=5)
        
        self.btn_copy_hwid = ctk.CTkButton(hwid_frame, text="Copy HWID", width=100, command=self.copy_hwid)
        self.btn_copy_hwid.pack(pady=(0, 10))

        ctk.CTkLabel(self, text="Please send your Hardware ID to the Admin to get a License Key.").pack(pady=5)
        
        self.entry_key = ctk.CTkEntry(self, width=450, placeholder_text="Paste your License Key here...")
        self.entry_key.pack(pady=15)
        
        self.btn_activate = ctk.CTkButton(self, text="Activate Now", fg_color="#28a745", hover_color="#218838", command=self.activate)
        self.btn_activate.pack(pady=10)

    def copy_hwid(self):
        self.clipboard_clear()
        self.clipboard_append(self.current_hwid)
        messagebox.showinfo("Copied", "Hardware ID copied to clipboard!")

    def activate(self):
        key = self.entry_key.get().strip()
        if not key:
            messagebox.showwarning("Warning", "Please enter a key!")
            return
            
        is_valid, message, data = verify_license_key(key)
        
        if is_valid:
            with open(LICENSE_FILE, "w") as f:
                f.write(key)
            messagebox.showinfo("Success", "Activation Successful!\n\n" + message)
            self.destroy() 
            self.on_success(data) 
        else:
            messagebox.showerror("Activation Failed", message)


# ================= MAIN VIDEO DOWNLOADER LOGIC =================

class VideoDownloader(ctk.CTk):
    def __init__(self, license_data=None):
        super().__init__()

        self.title(f"HERO Video Downloader PRO v{APP_VERSION} (Instagram, YT, TikTok)")
        self.geometry("1050x680")
        self.configure(padx=10, pady=10)

        self.save_folder = os.path.join(os.getcwd(), "Video Download")
        os.makedirs(self.save_folder, exist_ok=True)
        self.last_download_path = self.save_folder
        
        self.is_running = False
        self.links_data = {}
        self.license_data = license_data

        self.setup_ui()
        
        threading.Thread(target=self.check_for_updates, daemon=True).start()

    def setup_ui(self):
        frame_top = ctk.CTkFrame(self, fg_color="transparent")
        frame_top.pack(fill="x", pady=(0, 10))
        
        self.lbl_main_title = ctk.CTkLabel(frame_top, text="HERO Video Downloader PRO", font=("Segoe UI Black", 26), text_color="#008CBA")
        self.lbl_main_title.pack(side="left", padx=10)

        self.btn_check_update = ctk.CTkButton(frame_top, text="🔄 Check Update", width=120, fg_color="#ff9800", hover_color="#e68a00", text_color="black", command=lambda: threading.Thread(target=self.check_for_updates, args=(True,), daemon=True).start())
        self.btn_check_update.pack(side="right", padx=10)
        
        frame_res = ctk.CTkFrame(self)
        frame_res.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(frame_res, text="Select Video Resolution:", font=("Arial", 12, "bold")).pack(side="left", padx=10)
        
        self.resolution_var = tk.StringVar()
        self.combo_res = ctk.CTkOptionMenu(frame_res, variable=self.resolution_var, values=["Best", "1080p", "720p", "480p", "Audio Only (MP3)"])
        self.resolution_var.set("Best") 
        self.combo_res.pack(side="left", padx=10, pady=5)

        self.top_frame = ctk.CTkFrame(self)
        self.top_frame.pack(fill="x", pady=10)

        self.url_entry = ctk.CTkEntry(self.top_frame, placeholder_text="Paste URL here to scrap or download...", width=650)
        self.url_entry.grid(row=0, column=0, padx=10, pady=15)

        self.btn_add = ctk.CTkButton(self.top_frame, text="Paste & Add Link", fg_color="#28a745", hover_color="#218838", command=self.paste_and_add)
        self.btn_add.grid(row=0, column=1, padx=5)

        self.btn_scrape = ctk.CTkButton(self.top_frame, text="🔍 Scrap Link", fg_color="#9C27B0", hover_color="#7B1FA2", command=self.start_scrape)
        self.btn_scrape.grid(row=0, column=2, padx=5)

        self.mid_frame = ctk.CTkFrame(self)
        self.mid_frame.pack(fill="both", expand=True, pady=10)

        header_frame = ctk.CTkFrame(self.mid_frame, fg_color="gray50")
        header_frame.pack(fill="x")
        ctk.CTkLabel(header_frame, text="Video Title", width=250, anchor="w").grid(row=0, column=0, padx=10)
        ctk.CTkLabel(header_frame, text="Video URL", width=250, anchor="w").grid(row=0, column=1, padx=10)
        ctk.CTkLabel(header_frame, text="Size", width=80, anchor="e").grid(row=0, column=2, padx=10)
        ctk.CTkLabel(header_frame, text="Progress", width=200).grid(row=0, column=3, padx=10)
        ctk.CTkLabel(header_frame, text="Status", width=100).grid(row=0, column=4, padx=10)

        self.scroll_frame = ctk.CTkScrollableFrame(self.mid_frame, fg_color="transparent")
        self.scroll_frame.pack(fill="both", expand=True)

        queue_ctrl_frame = ctk.CTkFrame(self)
        queue_ctrl_frame.pack(fill="x", pady=5)
        self.btn_clear_all = ctk.CTkButton(queue_ctrl_frame, text="🗑 Clear Queue", fg_color="gray", command=self.clear_queue)
        self.btn_clear_all.pack(side="right", padx=10)

        self.bottom_frame = ctk.CTkFrame(self)
        self.bottom_frame.pack(fill="x", pady=10)

        self.path_label = ctk.CTkLabel(self.bottom_frame, text=f"Output: {self.save_folder}", wraplength=450, justify="left")
        self.path_label.pack(side="left", padx=(10, 5))

        self.btn_folder = ctk.CTkButton(self.bottom_frame, text="📁 Change Output", width=120, fg_color="#ff9800", hover_color="#e68a00", text_color="black", command=self.choose_folder)
        self.btn_folder.pack(side="left", padx=5)

        self.btn_open_folder = ctk.CTkButton(self.bottom_frame, text="📂 Open Folder", width=120, fg_color="#17a2b8", hover_color="#138496", command=self.open_folder)
        self.btn_open_folder.pack(side="left", padx=5)

        self.btn_start = ctk.CTkButton(self.bottom_frame, text="▶️ Start", fg_color="#008CBA", hover_color="#007399", width=100, command=self.start_download)
        self.btn_start.pack(side="right", padx=10)

        self.btn_stop = ctk.CTkButton(self.bottom_frame, text="⏹️ Stop", fg_color="#dc3545", hover_color="#c82333", width=80, command=self.stop_process, state="disabled")
        self.btn_stop.pack(side="right", padx=5)

        self.footer_frame = ctk.CTkFrame(self, height=30, fg_color="transparent")
        self.footer_frame.pack(fill="x", side="bottom")
        
        if self.license_data:
            user = self.license_data.get('user', 'Unknown')
            exp = self.license_data.get('exp', 'Unknown')
            status_text = f"✅ Licensed to: {user}   |   Valid until: {exp}"
            text_color = "#28a745"
        else:
            status_text = "⚠️ Unlicensed Version"
            text_color = "#dc3545"
            
        self.lbl_license_status = ctk.CTkLabel(self.footer_frame, text=status_text, text_color=text_color, font=("Arial", 12, "bold"))
        self.lbl_license_status.pack(side="left", padx=10, pady=2)
        

    # ================= UPDATE LOGIC =================
    def check_for_updates(self, manual_check=False):
        try:
            if manual_check:
                self.btn_check_update.configure(text="Checking...", state="disabled")
                
            response = requests.get(UPDATE_INFO_URL, timeout=5)
            response.raise_for_status()
            data = response.json()
            
            latest_version = data.get("version", APP_VERSION)
            download_url = data.get("url", "")
            release_notes = data.get("notes", "No release notes provided.")
            
            if manual_check:
                self.btn_check_update.configure(text="🔄 Check Update", state="normal")

            if latest_version > APP_VERSION:
                msg = f"Versionថ្មី {latest_version} អាចទាញយកបានហើយ!\n\nអ្វីដែលថ្មី:\n{release_notes}\n\nតើអ្នកចង់ Update ឥឡូវនេះទេ?"
                self.after(0, self.prompt_update, msg, download_url)
            elif manual_check:
                self.after(0, lambda: messagebox.showinfo("Up to date", "អ្នកកំពុងប្រើប្រាស់ Version ថ្មីបំផុតហើយ!"))
                
        except Exception as e:
            if manual_check:
                self.after(0, lambda: messagebox.showerror("Update Error", f"មិនអាចឆែក Update បានទេ សូមពិនិត្យអ៊ីនធឺណិតរបស់អ្នក។\n({e})"))
                self.after(0, lambda: self.btn_check_update.configure(text="🔄 Check Update", state="normal"))

    def prompt_update(self, message, download_url):
        if messagebox.askyesno("Update Available", message):
            threading.Thread(target=self.download_and_install_update, args=(download_url,), daemon=True).start()

    def download_and_install_update(self, download_url):
        try:
            self.after(0, lambda: self.btn_check_update.configure(text="Downloading...", state="disabled"))
            response = requests.get(download_url, stream=True, timeout=10)
            response.raise_for_status()
            temp_file = "update_temp.py"
            with open(temp_file, "wb") as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
                    
            current_file = os.path.abspath(__file__)
            os.replace(temp_file, current_file)
            self.after(0, self.restart_app)
        except Exception as e:
            self.after(0, lambda: messagebox.showerror("Update Error", f"មានបញ្ហាក្នុងការទាញយក Update:\n{e}"))
            self.after(0, lambda: self.btn_check_update.configure(text="🔄 Check Update", state="normal"))

    def restart_app(self):
        messagebox.showinfo("Update Success", "Update បានជោគជ័យ! កម្មវិធីនឹង Restart ឥឡូវនេះ។")
        os.execl(sys.executable, sys.executable, *sys.argv)

    # ================= UI AND FUNCTIONAL LOGIC =================
    def paste_and_add(self):
        try:
            data = self.clipboard_get()
            added_count = 0
            for line in data.split('\n'):
                clean_link = line.strip()
                if clean_link.startswith("http"):
                    self.add_row(clean_link)
                    added_count += 1
            if added_count == 0:
                messagebox.showinfo("Info", "No valid links found in clipboard.")
        except tk.TclError:
            messagebox.showwarning("Warning", "No data in clipboard.")

    def add_row(self, url, title="Unknown Title", size="--"):
        if url in self.links_data:
            return 

        row_frame = ctk.CTkFrame(self.scroll_frame)
        row_frame.pack(fill="x", pady=2)

        display_title = title if len(title) < 35 else title[:32] + "..."
        lbl_title = ctk.CTkLabel(row_frame, text=display_title, width=250, anchor="w")
        lbl_title.grid(row=0, column=0, padx=10)

        display_url = url if len(url) < 35 else url[:32] + "..."
        lbl_url = ctk.CTkLabel(row_frame, text=display_url, width=250, anchor="w")
        lbl_url.grid(row=0, column=1, padx=10)

        lbl_size = ctk.CTkLabel(row_frame, text=size, width=80, anchor="e")
        lbl_size.grid(row=0, column=2, padx=10)

        prog_bar = ctk.CTkProgressBar(row_frame, width=200)
        prog_bar.set(0)
        prog_bar.grid(row=0, column=3, padx=10)

        lbl_status = ctk.CTkLabel(row_frame, text="Waiting...", width=100)
        lbl_status.grid(row=0, column=4, padx=10)

        self.links_data[url] = {
            "frame": row_frame, 
            "title": lbl_title, 
            "size": lbl_size, 
            "prog": prog_bar, 
            "status": lbl_status
        }

    def start_scrape(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showwarning("Warning", "Please enter a URL to scrape first!")
            return
        
        self.btn_scrape.configure(state="disabled", text="Scraping...")
        threading.Thread(target=self.scrape_process, args=(url,), daemon=True).start()

    def scrape_process(self, url):
        ydl_opts = {'extract_flat': True, 'quiet': True}
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                found_count = 0
                if 'entries' in info:
                    for entry in info['entries']:
                        if entry:
                            link = entry.get('url') or entry.get('webpage_url')
                            entry_title = entry.get('title', 'Unknown Title')
                            if link:
                                self.add_row(link, title=entry_title)
                                found_count += 1
                    messagebox.showinfo("Success", f"Scraped {found_count} links successfully!")
                else:
                    title = info.get('title', 'Unknown Title')
                    self.add_row(url, title=title)
                    messagebox.showinfo("Success", "Found 1 link.")
            self.url_entry.delete(0, tk.END)
        except Exception as e:
            messagebox.showerror("Scraping Error", f"Failed to scrape:\n{str(e)}")
        finally:
             self.btn_scrape.configure(state="normal", text="🔍 Scrap Link")

    def clear_queue(self):
        if self.is_running:
            messagebox.showwarning("Warning", "Cannot clear queue while downloading.")
            return
        for widget in self.scroll_frame.winfo_children():
            widget.destroy()
        self.links_data.clear()

    def choose_folder(self):
        path = filedialog.askdirectory()
        if path:
            self.save_folder = path
            self.last_download_path = path 
            self.path_label.configure(text=f"Output: {self.save_folder}")

    def open_folder(self):
        path_to_open = self.last_download_path
        if not os.path.exists(path_to_open):
            path_to_open = self.save_folder
        try:
            if os.path.exists(path_to_open):
                if sys.platform == "win32":
                    os.startfile(path_to_open)
                elif sys.platform == "darwin": 
                    import subprocess
                    subprocess.Popen(["open", path_to_open])
                else: 
                    import subprocess
                    subprocess.Popen(["xdg-open", path_to_open])
            else:
                messagebox.showwarning("Not Found", "The folder does not exist yet!")
        except Exception as e:
            messagebox.showerror("Error", f"Could not open folder:\n{str(e)}")

    def stop_process(self):
        self.is_running = False
        self.btn_stop.configure(state="disabled")

    # ================= DOWNLOAD LOGIC =================
    def start_download(self):
        if not self.links_data:
            messagebox.showwarning("Warning", "Queue is empty. Add links first.")
            return

        ffmpeg_exists = shutil.which("ffmpeg") or os.path.exists(os.path.join(os.getcwd(), "ffmpeg.exe"))
        res_text = self.resolution_var.get()
        
        if not ffmpeg_exists and ("1080p" in res_text or res_text == "Best"):
            messagebox.showwarning("FFmpeg Missing", "ffmpeg.exe is missing!\n\nThe app will download lower quality (720p) to ensure it has sound.\n\nPlease put ffmpeg.exe in the app folder to enable 1080p downloads with sound.")

        self.is_running = True
        self.btn_start.configure(state="disabled")
        self.btn_stop.configure(state="normal")

        threading.Thread(target=self.download_worker, args=(res_text, ffmpeg_exists), daemon=True).start()

    def progress_hook(self, d):
        if not self.is_running:
             raise Exception("Stopped by user")

        url_context = d.get('info_dict', {}).get('webpage_url', None)
        
        current_url = None
        for key, value in self.links_data.items():
            if value["status"].cget("text").startswith("Down") or value["status"].cget("text").startswith("Merging"):
                current_url = key
                break
        
        target_url = url_context if url_context and url_context in self.links_data else current_url

        if target_url:
            info = d.get('info_dict', {})
            
            fetched_title = info.get('title')
            if fetched_title and "Unknown" in self.links_data[target_url]["title"].cget("text"):
                disp_title = fetched_title if len(fetched_title) < 35 else fetched_title[:32] + "..."
                self.links_data[target_url]["title"].configure(text=disp_title)

            total_bytes = d.get('total_bytes') or d.get('total_bytes_estimate')
            if total_bytes:
                size_mb = total_bytes / (1024 * 1024)
                self.links_data[target_url]["size"].configure(text=f"{size_mb:.1f} MB")

            if d['status'] == 'downloading':
                p = d.get('_percent_str', '0%').replace('%', '')
                p = p.replace('\x1b[0;94m', '').replace('\x1b[0m', '').strip()
                
                try:
                    val = float(p) / 100
                    self.links_data[target_url]["prog"].set(val)
                    self.links_data[target_url]["status"].configure(text=f"{p}%")
                except ValueError:
                    pass
                    
            elif d['status'] == 'finished':
                 self.links_data[target_url]["status"].configure(text="Merging... ⏳", text_color="#ff9800")
                 self.links_data[target_url]["prog"].set(1)

    def get_format_string(self, res_text, ffmpeg_exists):
        if not ffmpeg_exists:
             if "Audio" in res_text: return 'bestaudio/best'
             return 'best'
             
        if "1080p" in res_text: return 'bestvideo[height<=1080]+bestaudio/best'
        elif "720p" in res_text: return 'bestvideo[height<=720]+bestaudio/best'
        elif "480p" in res_text: return 'bestvideo[height<=480]+bestaudio/best'
        elif "Audio" in res_text: return 'bestaudio/best'
        else: return 'bestvideo+bestaudio/best'

    def download_worker(self, res_text, ffmpeg_exists):
        f_str = self.get_format_string(res_text, ffmpeg_exists)

        ydl_opts = {
            'outtmpl': os.path.join(self.save_folder, '%(uploader|Unknown Channel)s', '%(title)s #fblifestyle [%(id)s].%(ext)s'),
            'progress_hooks': [self.progress_hook],
            'format': f_str,
            'ignoreerrors': True,
            'quiet': True,
            'noprogress': True,
            'ffmpeg_location': os.getcwd() 
        }

        if ffmpeg_exists and "Audio" not in res_text:
            ydl_opts['merge_output_format'] = 'mp4'

        if "Audio" in res_text:
            ydl_opts['extract_audio'] = True
            ydl_opts['audio_format'] = 'mp3'

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                for url, components in self.links_data.items():
                    if not self.is_running:
                        break
                    
                    if components["status"].cget("text") == "Finished! ✅":
                        continue

                    components["status"].configure(text="Downloading...", text_color="blue")
                    
                    try:
                        info = ydl.extract_info(url, download=True)
                        try:
                            if info and 'entries' not in info:
                                final_filename = ydl.prepare_filename(info)
                                exact_folder = os.path.dirname(final_filename)
                                if os.path.exists(exact_folder):
                                    self.last_download_path = exact_folder
                        except Exception:
                            pass 

                        components["status"].configure(text="Finished! ✅", text_color="green")
                    except Exception as e:
                        if "Stopped by user" in str(e):
                            raise e
                        components["status"].configure(text="Error! ❌", text_color="red")
                        continue
                        
        except Exception as e:
             messagebox.showwarning("Stopped", "Process was stopped or encountered an error.")
        finally:
            self.is_running = False
            self.btn_start.configure(state="normal")
            self.btn_stop.configure(state="disabled")

# ================= BOOTSTRAPPER =================
if __name__ == "__main__":
    is_valid_license, _, license_data = check_saved_license()
    
    if is_valid_license:
        app = VideoDownloader(license_data=license_data)
        app.mainloop()
    else:
        def launch_main_app(data):
            app = VideoDownloader(license_data=data)
            app.mainloop()
            
        activation_app = LicenseVerificationApp(on_success_callback=launch_main_app)
        activation_app.mainloop()