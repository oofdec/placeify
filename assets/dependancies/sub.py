import os
import yt_dlp
import webvtt as vtt
import customtkinter as ctk
import requests
import math
import pywinstyles as pws

from pprint import pprint

appdata_path = os.getenv('APPDATA')
music_path = os.path.join(appdata_path,"placeify","music")
deno_path = ""


class SubTitleRenderer:
    def __init__(self, root):
        self.root = root

        self.lyrics = []

        self.FOCUS_INDEX = 10
        self.INTERPOLATE_INDEX = 0
        self.SCROLL_SPEED = 5

    def step_interpolation(self):
        self.INTERPOLATE_INDEX += (self.FOCUS_INDEX - self.INTERPOLATE_INDEX) / self.SCROLL_SPEED

    def update_widgets(self):
        spacing = 0.3

        for i in range(len(self.lyrics)):
            data = self.lyrics[i]
            y = 0.5 + ((i+1) - self.INTERPOLATE_INDEX) * spacing

            if y < 1 and 0 < y:
                relative_x = ((-abs((y)-0.5))/5)+0.05

                data["widget"].place(
                    relx=relative_x,
                    rely=y)
                
                distance = abs(y - 0.5)
                opacity = max(0, 1 - distance * 2)

                pws.set_opacity(data["widget"],opacity)
            else:
                data["widget"].place_forget()

    def remove_captions(self):
        for data in self.lyrics:
            data["widget"].destroy()
        self.lyrics.clear()

    def import_captions(self,path):
        try:
            captions = vtt.WebVTT(file=path)
            subtitles = captions.read(file=path)
        except Exception as e:
            print("Failed to load subtitles:\n"+str(e))
            return False
        
        self.remove_captions()

        for cue in subtitles:
            lyric_widget = ctk.CTkLabel(self.root,text=cue.text, font=("",24,"bold"),anchor="w",wraplength=350)

            s_hours, s_mins, s_secs = cue.start.split(":")
            #e_hours, e_mins, e_secs = cue.end.split(":")
            starttime = int(s_hours)*3600 + int(s_mins)*60 + float(s_secs) #time -> seconds
            #endtime = int(e_hours)*3600 + int(e_mins)*60 + float(e_secs)

            self.lyrics.append({
                "start":starttime,
                #"end":endtime,
                "text":cue.text,
                "widget":lyric_widget
                })
        return True

    def lift(self):
        for data in self.lyrics:
            data["widget"].lift()

            


def get_eng_subtitles(options):
    eng = []
    for data in options:
        if "english" in data["name"].lower():
            eng.append(data)
    return eng

def init(denopath):
    global deno_path
    deno_path = denopath #i dont have a better way of doin ts rns

def download_sub_options(url):
    ydl_opts = {
        "skip_download": True,
        "noplaylist": True,
        "quiet": True,
        "js_runtimes": {"deno": {"path": deno_path}},   # see note below
        "remote_components": ["ejs:github"],
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)

    # ytsearch / playlists wrap the video in "entries"
    if info.get("_type") == "playlist" or "entries" in info:
        entries = [e for e in info.get("entries", []) if e]
        if not entries:
            return None
        info = entries[0]

    return info.get("subtitles")
    

def download_subtitles(url):
    captions = None
    try:
        captions = requests.api.get(url).text
    except:
        return False

    return captions

def format_sub(sub):
    subtitles = []
    for lang_code, formats in sub.items():
        for current in formats:
            subtitles.append({
                "lang": lang_code,
                "ext": current.get("ext"),
                "url": current["url"],
                "name": current.get("name") or lang_code,
            })
    return subtitles

def filter_vtt(formsub):
    vtt_data = []
    for data in formsub:
        if data["ext"] == "vtt":
            vtt_data.append(data)
    return vtt_data

def format_search_query(title, artist):
    return f"ytsearch1:{title} {artist}"

def download_vtt_subtitles(URL_or_query):
    try:
        subtitle_options = download_sub_options(URL_or_query)
    except Exception as e:
        print("ERROR: "+str(e))
        return e

    formatted_sub = format_sub(subtitle_options)
    vtt_subs = filter_vtt(formatted_sub)

    if vtt_subs == []:
        return "No captions avalable or caption type not supported."

    return vtt_subs


def center_rel_widget(widget, rel_width, rel_height=None):

    if rel_height is None:
        rel_height = rel_width

    target_x = (1 - rel_width) / 2
    target_y = (1 - rel_height) / 2

    widget.place(
        relx=target_x,
        rely=target_y,
        relwidth=rel_width,
        relheight=rel_height
    )
    return target_x, target_y

class SubUI:
    def __init__(self,root):
        self.IMPORTING = "importing"
        self.LANG = "lang"
        self.DOWNLOADING = "downloading"
        self.SUCCSESS = "yay"
        self.language_widgets = []

        self.import_frame = ctk.CTkFrame(root,border_width=1)

        self.import_status = ctk.CTkLabel(self.import_frame,text="Fetching Subtitle Index...")
        self.import_progress = ctk.CTkProgressBar(self.import_frame,mode="indeterminate")

        self.lang_title = ctk.CTkLabel(self.import_frame,text="Language Options:",font=("",16,"bold"),anchor="w",height=9)

        self.lang_sep = ctk.CTkFrame(self.import_frame,fg_color="#737373",corner_radius=10,height=2)
        
        self.lang_reccomended = ctk.CTkLabel(self.import_frame,text="Reccomended",font=("",13,"normal"),anchor="w",height=9)
        self.lang_optionframe = ctk.CTkScrollableFrame(self.import_frame,fg_color="#090909")

    def select_language(self,name, url, filename):
        self.set_UI(self.DOWNLOADING, name)
        self.clear_lang_widgets()

        captions = download_subtitles(url)
        self.set_UI(self.SUCCSESS)
        if captions:
            with open(os.path.join(music_path, filename+".vtt"), "w",encoding="utf-8") as f:
                f.write(captions)
        else:
            self.import_status.configure(text="failed to download subtitles.")

        

    def set_UI(self,type, extra=""):
        self.import_status.pack_forget()
        self.import_progress.pack_forget()
        self.lang_title.pack_forget()
        self.lang_optionframe.pack_forget()
        self.lang_reccomended.pack_forget()
        self.lang_sep.pack_forget()

        if type == self.IMPORTING:
            self.import_status.pack(pady=(100,10))
            self.import_status.configure(text="Fetching Subtitle Index...",font=("",13,"normal"))

            self.import_progress.pack()
            self.import_progress.start()

        if type == self.DOWNLOADING:
            self.import_status.pack(pady=(100,10))
            self.import_status.configure(text=f"Downloading Subtitles...\n({extra})",font=("",13,"normal"))

            self.import_progress.pack()
            self.import_progress.start()

        if type == self.SUCCSESS:
            self.import_status.pack(pady=(100,10))
            self.import_status.configure(text=f"Subtitles Successfully \ndownloaded!\n\nYou can close \nthis view now",font=("",13,"bold"))


    def clear_lang_widgets(self):
        for widget in self.language_widgets:
            widget.destroy()
        self.language_widgets.clear()

    def create_lang_options(self,options, filename):
        self.clear_lang_widgets()
        self.set_UI(None) #determinate

        self.lang_title.pack(pady=2,padx=5,fill=ctk.X)
        self.lang_sep.pack(fill=ctk.X,padx=10,pady=(0,5))
        
        eng = get_eng_subtitles(options)
        if eng != []:
            self.lang_reccomended.pack(pady=1,padx=5,fill=ctk.X)
            for lang in eng:
                option_button = ctk.CTkButton(self.import_frame,text=lang["name"],height=9,fg_color="#0E0E0E",anchor="w",hover_color="#424242", command=lambda n=lang["name"],u=lang["url"]: self.select_language(n,u,filename))
                option_button.pack(pady=1,padx=5,fill=ctk.X)
                self.language_widgets.append(option_button)

        self.lang_optionframe.pack(pady=2,padx=5,fill=ctk.BOTH)

        for lang in options:
            option_button = ctk.CTkButton(self.lang_optionframe,text=lang["name"],height=9,fg_color="#202020",anchor="w",hover_color="#424242", command=lambda n=lang["name"],u=lang["url"]: self.select_language(n,u,filename))
            option_button.pack(pady=1,fill=ctk.X)
            self.language_widgets.append(option_button)
