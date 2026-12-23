import math
import time
import shutil

import customtkinter as ctk, tkinter
from tkinter import font as tkfont
from tkinter import messagebox as mb
from tkinter import filedialog as fd
from PIL import Image, ImageDraw
import pywinstyles

from mutagen import File
from mutagen.easyid3 import EasyID3
from mutagen.id3 import ID3
from mutagen.mp3 import MP3
from mutagen.wave import WAVE
from mutagen.oggvorbis import OggVorbis

from pygame import mixer

import yt_dlp
import requests
from yt_dlp.utils import sanitize_filename

import os, sys, gc, io, re
from pathlib import Path
import threading

import asyncio
from pypresence import Presence

import json
import ctypes
import subprocess
import random

from pprint import pprint

import assets.dependancies.changelogs as changelogs
import assets.dependancies.ui.home_ui as home_ui
import assets.dependancies.multinstance as mutinstance
import assets.dependancies.sub as sub
from assets.dependancies.miniplayer import MiniPlayerInterface


# HIGHEST PRIORITY:

# SECOND PRIORITY
    # add an "organize" button to the songframes option button, and a menu ofc,
    #add a "..." button to the library menu, make it contain delete and renameing functions.
    #add a "More ->" button, replaces clear all buton, shows MORE stuff :D
        #random playlists, songs from artists, ect
        #will require to have all_lib_sogns change format a bit

    # visualzier

# COMPLETELY OPTIONAL:
    #advanced bookmark editor (select bookmarks - renaming func, moving, deleting)
    # full edit menu  - title, image, author

    # mutiscreen support - i guess i KINDA did that..? you can have the uh miniplayer go on another screen if its set to extend.

app_arguments = sys.argv
def init_passes():
    mutinstance.main(app_arguments, open_import_menu)

    if sys.platform == "win32":
        CREATE_NO_WINDOW = subprocess.CREATE_NO_WINDOW
    else:
        CREATE_NO_WINDOW = 0
        mb.showwarning("Untested platform",f"You are running this app on a unsuported OS, ({sys.platform}) expect bugs and errors.")

APP_VERSION = 18
default_settings = {
    "scroll_speed":0.08,
    "blur_amount":0.25,
    "infobar_opacity":1,
    "use_disc":True,
    "load_imgs":True,
    "img_que":False,
    "console_startup":False,
    "version":APP_VERSION,
    "openwidth_assigned":False,
    "volume":0.5,
    "image_compression":"Fit Resize",
    "font":"Arial",
    "subtitles":True,
    "focus_animations":True,
    "miniplayer_startup":False,
    "miniplayer_geometry":"350x500+100+100"
    }

bookmarks = []         # bookmark placements {}
bookmark_frames = []   # bookmark UI

recent_songs = []      # the.. recent songs.? was that not clear enough?
library_data = []      # artists, and playback counts
all_songs = []         # current loaded songs
song_directorys = {}   # where songs are stored

appdata_path = os.getenv('APPDATA')

placeify_path = os.path.join(appdata_path,"placeify")
music_path = os.path.join(appdata_path,"placeify","music")
settings_path = os.path.join(placeify_path,"settings.json")
bookmarks_path = os.path.join(appdata_path,"placeify","bookmarks.json")
directorys_path = os.path.join(appdata_path,"placeify","directorys.json")
recents_path = os.path.join(appdata_path,"placeify","recents.json")
library_path = os.path.join(appdata_path,"placeify","library.json")

is_new_user = False
is_transfering = False
is_v12_format = False

in_menu = False

if not os.path.exists(placeify_path):
    is_new_user = True

if not os.path.exists(recents_path) and not os.path.exists(directorys_path):
    is_transfering = True

def safe_mkdir(dirname):
    if not os.path.exists(dirname):
        os.mkdir(dirname)
        print(f"✅path {dirname} created")
    else:
        print(f"ℹ️path {dirname} already exists")

def safe_create_appdata_save(path, default_value):
    if not os.path.exists(path):
        with open(path,"w") as f:
            f.write(json.dumps(default_value))
        print(f"✅{path} created")
    else:
        print(f"ℹ️{path} already exists")

def build_library_index(create_anyways=False):
    global library_data
    reserve = library_data.copy()
    library_data.clear()

    print(not os.path.exists(library_path) or create_anyways)
    if not os.path.exists(library_path) or create_anyways:
        print("ℹ️ rebuilding library index...")
        songs = os.listdir(music_path)

        for song in songs:
            song_status = valid_audio_name(song)
            if song_status == "song":
                uploader = ""
                song_lenght = 0
                song_path = os.path.join(music_path,song)
                try:
                    song_data = ID3(song_path)
                    uploader = song_data.get("TPE1").text[0]
                except:
                    pass
                try:
                    song_data = File(song_path)
                    song_lenght = int(song_data.info.length)
                except:
                    pass

                reverved_playback = 0
                reverved_playeddate = 0
                for data in reserve:
                    if data["name"] == song:
                        try:
                            reverved_playback = data["playback"]
                        except:
                            pass
                        try:
                            reverved_playeddate = data["last played"]
                        except:
                            pass
                        break

                library_data.append({
                    "name":song,
                    "uploader":uploader,
                    "playback":reverved_playback,
                    "last played":reverved_playeddate,
                    "lenght":song_lenght
                })

        with open(library_path, "w") as f: #write data regardless
            f.write(json.dumps(library_data))
        print("✅ library index saved!")
    else:
        print("ℹ️ library index already exists")


def find_best_music_dir(): # this is so stable trust bro trust
    safe_mkdir(placeify_path)
    safe_mkdir(music_path)

    safe_create_appdata_save(settings_path,default_settings)
    safe_create_appdata_save(bookmarks_path,[])
    safe_create_appdata_save(directorys_path,{music_path:[]})
    safe_create_appdata_save(recents_path,[])
    build_library_index()

    return music_path

valid_audio_tails = [
    ".mp3",
    ".ogg",
    ".wav"
]

def valid_audio_name(name):
    _, tail = os.path.splitext(name)

    if tail == "":
        return "dir"
    elif tail in valid_audio_tails:
        return "song"
    else:
        return None

# BASE INITS---MUSIC DIRS-----------------
GLOBAL_MUSIC_DIR = find_best_music_dir()
BASE_DIR = GLOBAL_MUSIC_DIR

mixer.init()

def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

def get_specialapp_path(name):
    name = os.path.join("assets","downloading",name)
    appname = name + ".exe"

    if hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, appname)
    else:
        return os.path.join(appname)

def get_exe_path():
    if getattr(sys, "frozen", False):
        return Path(sys.executable)

    return Path(__file__).resolve()


def update_presence(state, details):
    if not failed_presense and saved_settings["use_disc"]:
        if state == "":
            state = None

        try:
            rpc.update(
                state=state,
                details=details,
                large_image="main",
                large_text="LARGE TEXT"
            )
        except Exception as e:
            print("RPC Error:\n"+str(e))

def truncate_string(text, limit = 125):
    if len(text) <= limit:
        return text
    
    return text[:limit] + ("..." if limit > 3 else "")

def connect_presence():
    if safe_settings_grab("use_disc") == 1:
        global failed_presense, rpc_loop

        try:
            rpc_loop = asyncio.new_event_loop()
            asyncio.set_event_loop(rpc_loop)

            rpc.connect()
            rpc.update(
                state=random.choice(["chudding out", "selecting a song..", "doin nothing", "placeing it rn"]),
                details="in the menus",
                large_image="main",
                large_text="large text"
            )

            failed_presense = False
        except Exception as e:
            print("Presence failed:", e)
            failed_presense = True

#-----------------------------------------------------------------------------------------------------------
#-----------music file stuff--------------------------------------------------------------------------------

                
def safeload_song(name, usedir=False, get_artist=False):
    if usedir:
        song_dir = name
    else:
        song_dir = os.path.join(music_path,name)
    name = os.path.basename(song_dir)

    uploader = ""
    image_data = None

    try:
        audio = ID3(song_dir)
    except: #no ID3 tag
        image_data = Image.new("RGB",(1,1),"#000000")
        return [image_data, song_dir, name, uploader]
    
    try:
        if get_artist:
            uploader = audio.get("TPE1").text[0]
        else:
            uploader = ""
    except:
        pass

    try:
        for tag in audio.values():
            if tag.FrameID == "APIC":
                image_data = Image.open(io.BytesIO(tag.data))
                break
    except Exception:
        image_data = Image.new("RGB",(1,1))  

    return [image_data, song_dir, name, uploader]

def safe_settings_grab(name):
    global saved_settings
    if name in saved_settings:
        #print(f"✅recall setting name {name}") #OH MY GOD      SHUT. UP.
        return saved_settings[name]
    else:
        if name in default_settings:
            print(f"⚠️outdated save for '{name}', returning current default '{default_settings[name]}'")
            default = default_settings[name]

            saved_settings[name] = default
            return default
        else:
            print(f"❌ invalid setting name '{name}', no references or defaults found.")
            return None

def play_current_selected_library_song():
    global PLAYING_INDEX
    PLAYING_INDEX = None
    select_song(songdir=os.path.join(music_path,current_song_hover))

def maintain_library_aftermenu(): #i hate this bro why is it like this
    reset_menu_layers()
    bg_frame.place(relwidth=1,relheight=1)
    pywinstyles.set_opacity(bg_frame, 0.8)

def close_delete_menu():
    animate_close_menu(delete_frame,0.15,1,False)
    
    root.after(400, maintain_library_aftermenu) #exactly 800

def delete_song(name:str):
    global PLAYING_INDEX
    '''FULLY remove a song, from the library and everythin'''
    if CURRENT_TRACKDATA:
        if os.path.basename(CURRENT_TRACKDATA[2]) == name:
            mixer.music.stop()
            mixer.music.unload()

    try:
        pass
        os.remove(os.path.join(music_path,name))
    except:
        print("Failed to remove song due to permission errors.")
        return

    #ok i just wanna say that this is the most convoluted peice of code i have ever written and i love it

    copy_directorys = song_directorys.copy() #we can delete data WHILE iterateing over it.
    for directory in list(copy_directorys.keys()): # we need to do this DREADFUL loop thing since there can be mutiple songs in one directory :(
        for i in range(len(copy_directorys[directory])):
            if name in copy_directorys[directory]:
                song_index = copy_directorys[directory].index(name)
                song_directorys[directory].pop(song_index)

    for i in range(len(library_data)):
        data = library_data[i]
        if data["name"] == name:
            library_data.pop(i)
            break

    recent_songs.remove(name)

    PLAYING_INDEX = None
    reload_all_lib_songs()
    load_song_library()

    reload_current_directory_ui()
    close_delete_menu()


def delete_from_library_menu():
    delete_song_title.configure(text=sanatize_UI_songname(current_song_hover))
    bg_frame.place(relwidth=1,relheight=1)

    reset_menu_layers()

    close.place_forget()

    delete_song_btn.configure(command=lambda:delete_song(current_song_hover))
    animate_open_menu(delete_frame,-1,0.15,True)

current_song_hover = None
def hover_library_song(event, row,name):
    global current_song_hover
    row.configure(fg_color="#252525")

    add_song_to_library_button.place(in_=row, relx=0.8, y=5)
    play_song_from_library_button.place(in_=row, relx=0.6, y=5,relwidth=0.2)
    remove_song_from_library_button.place(in_=row, relx=0.4, y=5,relwidth=0.2)

    add_song_to_library_button.lift()  
    play_song_from_library_button.lift()
    remove_song_from_library_button.lift()

    current_song_hover = name

def leave_library_song(event, row):
    # i have abolsutely no clue what the hell this dose but it works so....
    x, y = row.winfo_pointerxy()
    under = row.winfo_containing(x, y)
    if under is not None and (under is row or str(under).startswith(str(row))
                              or under is add_song_to_library_button._canvas
                              or str(under).startswith(str(add_song_to_library_button))):
        return
    row.configure(fg_color="#121212")

    add_song_to_library_button.place_forget()
    play_song_from_library_button.place_forget()
    remove_song_from_library_button.place_forget()

def get_all_songs_used(dict:dict, include_folders=False):
    keys = list(dict.keys())
    result = []
    for key in keys:
        songs_in_cdir = dict[key]
        valid_songs = []

        if not include_folders:
            for item in songs_in_cdir:
                if valid_audio_name(item) == "song":
                    valid_songs.append(item)
        result.extend(valid_songs)
    return result

def library_song_ui_template(name):
    row = ctk.CTkFrame(library_song_menu, height=40, fg_color="#121212")
    row.pack(fill="x", pady=5)

    title = ctk.CTkLabel(row, text=name[:-4], justify="left", font=(GLOBAL_FONT, 12))
    title.place(x=5, y=5)

    row.bind("<Enter>", lambda e, r=row, n=name: hover_library_song(e, r,n))
    row.bind("<Leave>", lambda e, r=row: leave_library_song(e, r))
    title.bind("<Enter>", lambda e, r=row, n=name: hover_library_song(e, r,n))
    title.bind("<Leave>", lambda e, r=row: leave_library_song(e, r))

    return row, title


def songframe_template(name):
    song_frame =  ctk.CTkFrame(root,width=300,height=40)
    image_label = ctk.CTkLabel(song_frame,width=300,height=40,text="")

    #i tried adding rounded corners here, but even adding another frame cant "crop" it, its hard to explain but in short: it's not possible.

    image = folder_image if valid_audio_name(name) == "dir" and name != "<< Back" else None
    title_label = ctk.CTkLabel(song_frame, text=f" {sanatize_UI_songname(name)} ", font=(GLOBAL_FONT, 20, "bold"), image=image,compound="right",corner_radius=10 if valid_audio_name(name) == "song" else 0,fg_color="#2B2B2B",bg_color="#2A2929")
    pywinstyles.set_opacity(title_label,1,color="#2A2929")
    
    image_label.place(relx=0.5, rely=0.5, anchor="center")
    title_label.place(relx=0.5, rely=0.5, anchor="center")

    image_label.ctkimage = None

    return song_frame, image_label, title_label


library_songs = []
def load_song_library(): #only ran once, put the name and widget into library_songs    
    for widget, _, _ in library_songs:
        widget.destroy()
    library_songs.clear()

    reload_all_lib_songs()

    for name in all_library_songs:
        widget, label = library_song_ui_template(name)
        library_songs.append((widget,name,label))

    library_menu_info.configure(text=f"{len(all_library_songs)} Songs  ")

def rebind_all_songframes():
    global songframe_option_index
    songframe_option_index = None
    songframe_option_button.place_forget()

    for i in range(len(song_frames)):
        song_frame, image_label, title_label = song_frames[i]
        if i <= len(all_songs)-1: #if in range
            image_label.bind("<Button-1>", lambda event, idx=i: bind_songframe_button_thing(idx))
            title_label.bind("<Button-1>", lambda event, idx=i: bind_songframe_button_thing(idx))
            image_label.bind("<Enter>", lambda event, idx=i:enter_songframe(event,idx))
            title_label.bind("<Enter>", lambda event, idx=i:enter_songframe(event,idx))
            image_label.bind("<Leave>", bind_leave_cursor)
            title_label.bind("<Leave>",bind_leave_cursor)

        else:
            if title_label.cget("text") == "<< Back":
                song_frame.bind("<Button-1>", lambda event, idx="back": bind_songframe_button_thing(idx))
                title_label.bind("<Button-1>", lambda event, idx="back": bind_songframe_button_thing(idx))

            apply_hover_effects(image_label)
            apply_hover_effects(title_label)

def sanatize_UI_songname(name):
    name = os.path.basename(name)
    head, _ = os.path.splitext(name)
    name = head.strip()
    return name

def sanatize_imported_songname(name): #oohohhh i dont like that..  #every song stored inside the system should have a .mp3, it should only by removed when shown on the UI. 
    name = os.path.basename(name)

    if valid_audio_name(name) == "song":
        name += ".mp3"
    return name

def lw_add_song(name, include_cdir=False, uploader=""): #im calling theese "lightweight" functions, they're designed to replace the constant full cache refresh that is currently used.
    exists_in_library = False
    for data in library_data:
        if data["name"] == name:
            exists_in_library = True
            break

    if not exists_in_library:
        library_data.append({
            "name":name,
            "uploader":uploader,
            "playback":0,
            "last played":0
        })

        library_song_widget, label = library_song_ui_template(name)
        library_song_widget.pack()
        library_songs.append((library_song_widget,name, label))

        all_library_songs.append(name)

    if include_cdir:
        lw_append_song_to_cdir(name)
    rebind_all_songframes()


def lw_append_song_to_cdir(name):  #this should NOT be used      - edit: uh.. for what? fym dont use???? WHY ARE WE USING IT THEN???
    global song_directorys
    songframe, image_label, title_label = songframe_template(name) #get UI (name is sanatized in template)

    i = len(all_songs)

    image_label.bind("<Button-1>", lambda event, idx=i: bind_songframe_button_thing(idx))
    title_label.bind("<Button-1>", lambda event, idx=i: bind_songframe_button_thing(idx))
    image_label.bind("<Enter>", lambda event, idx=i:enter_songframe(event,idx))
    title_label.bind("<Enter>", lambda event, idx=i:enter_songframe(event,idx))
    image_label.bind("<Leave>", bind_leave_cursor)
    title_label.bind("<Leave>",bind_leave_cursor)
    
    song_data = safeload_song(name)
    
    if safe_settings_grab("load_imgs"):
        if safe_settings_grab("image_compression") == "Strip Images":
            song_data[0] = strip_songframe_image(song_data[0])
        elif safe_settings_grab("image_compression") == "Fit Resize":
            song_data[0] = fit_image_vertically_to_frame(song_data[0])

    all_songs.append(song_data)

    image_label.ctkimage = ctk.CTkImage(all_songs[i][0],size=all_songs[i][0].size)
    image_label.configure(image=image_label.ctkimage)

    song_frames.insert(i,(songframe, image_label, title_label)) #registster to UI data (tell update songframes that this frame should move)
    song_directorys[GLOBAL_MUSIC_DIR].append(name) # register to directory
    song_directorys[GLOBAL_MUSIC_DIR].sort() #sort
    
    reset_menu_layers()

def direct_children(parent, paths):
    parent = Path(parent).resolve()
    return [p for p in paths if Path(p).resolve().parent == parent]

def get_song_list_from_dir(path:str):
    result = []

    keys = song_directorys.keys()  # Returns a dict_keys view
    keys = list(keys) 
    for i in range(len(keys)):
        if keys[i] == path:
            result.append(keys[i])

        direct_directorys = direct_children(keys[i],keys)
        if direct_directorys:
            result.extend(direct_directorys)
    return result


def compile_music_cache(): 
    global in_menu
    in_menu = True

    music_dir = song_directorys[GLOBAL_MUSIC_DIR] #list of all song names in selected dir
    songlenght = len(music_dir) #i reuse this anyways so
    all_songs.clear()

    root.configure(cursor="watch")

    loading_progress.place(relwidth=1,x=0,y=0)
    loading_progress.lift()
    for i in range(songlenght):
        songname = music_dir[i]
        audio_type = valid_audio_name(songname)

        if audio_type == "dir":
            all_songs.append((Image.new("RGBA",size=(1,1)),None,songname,""))
        elif audio_type == "song":
            song_data = safeload_song(songname)

            if safe_settings_grab("load_imgs"):
                if safe_settings_grab("image_compression") == "Strip Images":
                    song_data[0] = strip_songframe_image(song_data[0])
                elif safe_settings_grab("image_compression") == "Fit Resize":
                    song_data[0] = fit_image_vertically_to_frame(song_data[0])

            all_songs.append(song_data)

        loading_progress.set((i+1)/songlenght)
        root.update()

    root.configure(cursor="arrow")
    loading_progress.place_forget()
    in_menu = False

def show_console():
    ctypes.windll.kernel32.AllocConsole()
    sys.stdout = open("CONOUT$", "w")
    sys.stderr = open("CONOUT$", "w")

def transfer_directory_to_library():
    song_directorys.clear()

    for droot, dirs, files in os.walk(GLOBAL_MUSIC_DIR): #1: reserve format
        directory_items = []

        directory_items.extend(files)
        directory_items.extend(dirs)

        song_directorys[droot] = directory_items

    for droot, dirs, files in os.walk(GLOBAL_MUSIC_DIR):  #2: move everything to music root
        for filename in files:
            try:
                shutil.move(os.path.join(droot,filename),music_path)
            except:
                pass

    for droot, dirs, files in os.walk(GLOBAL_MUSIC_DIR,topdown=False): #3: cleanup
        if droot != music_path:
            for filename in files:
                os.remove(os.path.join(droot,filename))
            try:
                os.rmdir(droot)
            except:
                print(f"Failed to remove {droot}")
    #i totally forgot, bookmarks dont use directorys, soo we dont gotta do anything :D

    safe_create_appdata_save(directorys_path,song_directorys)
    safe_create_appdata_save(recents_path,[])

if not is_new_user and is_transfering:
    transfer_directory_to_library() #so there IS a menu for this but i'm not using it cuz 1. too fast- 2. root isnt defined yet and it'd look weird to do it later so its fine really but you can still emulate the screen if you want, it's in changelogs.py

def apply_hover_effects(widget):
    widget.bind("<Enter>", lambda e:root.configure(cursor="hand2"))
    widget.bind("<Leave>", lambda e:root.configure(cursor="arrow"))


#SETTINGS RECALL------------------------------

with open(settings_path,"r") as f:
    try:
        saved_settings = json.loads(f.read())
    except:
        print("⚠️ settings courrupted - could not read setting json. restoring defaults")
        saved_settings = default_settings #fallback if courrupted settings

        with open(settings_path, "w") as f:
            f.write(json.dumps(saved_settings))
        print("   └ ℹ️default settings restored.")

if safe_settings_grab("console_startup"):
    show_console()
    print("   🧰 DEBUG MODE ON --------------------------------------------------------\n   This console can only be created AFTER some logging has already occured, and are therefor hidden.\n for the full console, download the full open-source version of this program.\n----------------------------------------------------------- ")
print("GLOBAL DIR: "+GLOBAL_MUSIC_DIR)


with open(bookmarks_path,"r") as f:
    try:
        bookmarks = json.loads(f.read())
        print("✅ sucessfully loaded bookmarks")
    except:
        print("🔴 bookmarks courrupted - could not read json. Deleteing everything :(")

        with open(bookmarks_path, "w") as f:
            f.write(json.dumps([]))

        bookmarks = []

with open(directorys_path,"r") as f:
    try:
        song_directorys = json.loads(f.read())
        print("✅ sucessfully loaded directorys")
    except:
        mb.showerror("Directorys courrupted","The directorys.json file has been courrupted and cannot be read correctly. Your file will be preserved for now, hovever data cannot be read. If you changed this file yourself, please undo that change, or find a online 'json repair tool.'")
        song_directorys = {}

with open(recents_path,"r") as f:
    try:
        recent_songs = json.loads(f.read())
        print("✅ sucessfully loaded recents")
    except:
        print("🔴 recents courrupted - could not read json")

        with open(recents_path, "w") as f:
            f.write(json.dumps([]))

        recent_songs = []

with open(library_path,"r") as f:
    try:
        library_data = json.loads(f.read())
        print("✅ sucessfully loaded library data")
    except:
        print("🔴 library index courrupted - could not read json")

        build_library_index(create_anyways=True)

#DISCORD------------------
CLIENT_ID = "1532524855130587216"
rpc = Presence(CLIENT_ID)
failed_presense = False
threading.Thread(target=connect_presence, daemon=True).start()

def cubic_bounce(start, end, t, bounce_mult=0.25):
    if t < 0: t = 0
    if t > 1: t = 1

    base = 1 - (1 - t)**3
    bounce = math.sin(t * math.pi) * (1 - t) * bounce_mult

    return start + (end - start) * (base + bounce)

def cubic_in(t, start, end):
    return start + (end - start) * (t ** 3)

def cubic_out(t, start, end):
    return start + (end - start) * (1 - (1 - t) ** 3)

ffmpeg_path = get_specialapp_path("ffmpeg")
deno_path = get_specialapp_path("deno")
sub.init(deno_path)

def check_specalpath(path):
    if os.path.exists(path):
        print(f"✅ {path} Exists")
    else:
        print(f"❌ {path} not found - expect errors when downloading ")

print("🌟 special paths: -----------------")
check_specalpath(deno_path)
check_specalpath(ffmpeg_path)

ANSI_RE = re.compile(r'\x1b\[[0-9;]*m') #adachi rei?  no?  they sound alike..
def download_progress_hook(d):
    def update_ui():

        yt_import_console.configure(state="normal")

        if d['status'] == 'downloading':
            print(d.get('_percent_str') or d.get('progress'))
            percent = d.get('_percent_str') or d.get('progress')\
            
            if percent:
                yt_import_console.insert(ctk.END, f"{percent}\n")

        elif d['status'] == 'finished':
            yt_import_console.insert(ctk.END, "✅ Download finished, post-processing...\n") #stright outta the docs 😭😭

        yt_import_console.see(ctk.END)
        yt_import_console.configure(state="disabled")

    root.after(0, update_ui) #force ui to update


def reload_all_lib_songs():
    all_library_songs.clear()

    songs = os.listdir(music_path)
    for current_song in songs:
        audio_status = valid_audio_name(current_song)
        if audio_status == "song":
            all_library_songs.append(current_song)

def download_youtube(url):
    yt_import_console.insert(ctk.END, "Starting download...")
    root.update()

    ydl_opts = {
        "format": "bestaudio/best",

        "postprocessors": [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3"},
            {"key": "FFmpegThumbnailsConvertor", "format": "jpg"},
            {"key": "EmbedThumbnail"},
            {"key": "FFmpegMetadata"},
        ],
        "writethumbnail": True,
        "ffmpeg_location": ffmpeg_path,
        "outtmpl": f"{music_path}/%(title)s.%(ext)s",
        "js_runtime": f"deno:{deno_path}",
        "remote_components": ["ejs:github"],
        "progress_hooks": [download_progress_hook],
        "noplaylist": not yt_playlist_check.get(),
        "verbose": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)

    return info


#-----------------------------------------------------------------------------------------------------------
#-----------UI Stuff--------------------------------------------------------------------------------
root = ctk.CTk("#000000")
root.geometry("700x400")
root.title("placeify")
root.resizable(width=False,height=False)

ctk.set_appearance_mode("dark")

root_w = 700
root_h = 400

folder_obj = Image.open(resource_path("assets/folder.png"))
folder_image = ctk.CTkImage(folder_obj,size=(23,16))

more_options_obj = Image.open(resource_path("assets/more_options.png"))
more_options_image = ctk.CTkImage(more_options_obj,size=(9,32))

download_sub_img_obj = Image.open(resource_path("assets/download_sub.png"))
download_sub_image = ctk.CTkImage(download_sub_img_obj,size=(16,16))

placeify_ico = resource_path("assets/placeify.ico")

pause_state = ctk.BooleanVar(value=False) # unpaused
FOCUS_INDEX = 0 # internal index
RENDER_INDEX = 0 # UI index- for offset
PLAYING_INDEX = None # for ui state holding
CURRENT_TRACKDATA = ()
GLOBAL_FONT = safe_settings_grab("font")
song_frames = [] # a list containing all of the ui elemets for showing the songs
recent_frames = [] #only for recent songs, i mean its not wrong since it techianlly not apart of the scrolling thing... again, if you read the v12 changlog- i still dont have a name for it.
all_library_songs = []

current_music_lenght = 0
playing_xoffset = 0 #an offset applyed to the current played song
global_x_offset = 0 # applys to all widgets for switching diretorys

seek_offset = 0      # position (seconds) within the track where playback last started/resumed
play_start_time = 0  # time.time() when playback last started/resumed

seed = random.randint(0,10000000) #i doooooooooo kinda need that for laterrrr....
random.seed(seed) # i dunno, it didnt really feel random for me before \_=-=_/

current_subtitle = sub.SubTitleRenderer(root, GLOBAL_FONT)
#--------------------------------------------------------------------------------
#FUNCTIONS ----------------------------------------------------------------------
#--------------------------------------------------------------------------------
def get_current_track_pos():
    """Current position in the track, in seconds. Safe to call whether playing or paused."""
    if pause_state.get():
        return seek_offset
    return seek_offset + (time.time() - play_start_time)

def manage_pause(customstate=None):
    global seek_offset
    global play_start_time

    if CURRENT_TRACKDATA == (): # no track loaded
        return

    if customstate == None:
        current_state = not(pause_state.get())
    else:
        current_state = customstate

    if current_state: # true = paused
        # fold whatever time has passed since the last play/resume into seek_offset,
        # so we "freeze" the exact position instead of losing track of it

        #yeah whatever you say anthropic

        seek_offset = get_current_track_pos()
        mixer.music.pause()

        pause_butt.configure(text="▶️")
        miniplayer_interface.pause_button.configure(text="▶️")
    else:
        mixer.music.play(start=seek_offset)
        play_start_time = time.time()

        pause_butt.configure(text="⏸️")
        miniplayer_interface.pause_button.configure(text="⏸️")

    pause_state.set(current_state)


def skip_next_song():
    global PLAYING_INDEX
    global FOCUS_INDEX

    if PLAYING_INDEX != None:
        sus_index = (PLAYING_INDEX+1)%(len(all_songs))

        PLAYING_INDEX = (PLAYING_INDEX+1)%(len(all_songs))
        FOCUS_INDEX = PLAYING_INDEX

        if valid_audio_name(all_songs[sus_index][2]) == "song":
            select_song(PLAYING_INDEX)


def skip_backwards_song():
    global PLAYING_INDEX
    global FOCUS_INDEX

    if PLAYING_INDEX != None:
        sus_index = (PLAYING_INDEX-1)%(len(all_songs))

        PLAYING_INDEX = (PLAYING_INDEX-1)%(len(all_songs))
        FOCUS_INDEX = PLAYING_INDEX

        if valid_audio_name(all_songs[sus_index][2]) == "song":
            select_song(PLAYING_INDEX)



def find_random_valid_song_in_dir(): #its messy- but still better then theoretically looping indefinitely.
    global PLAYING_INDEX
    
    current_song = CURRENT_TRACKDATA[2] if CURRENT_TRACKDATA else None
    #print(all_songs)

    valid_dirs = []
    for song in all_songs:
        song_name = song[2]
        audio_status = valid_audio_name(song_name)
        if audio_status == "song" and song_name != current_song:
            valid_dirs.append(song_name)

    if len(valid_dirs) < 1:
        return None

    return random.choice(valid_dirs)


def restart_current_song():
    if CURRENT_TRACKDATA != ():
        songname = CURRENT_TRACKDATA[1]
        select_song(songdir=songname)


def random_song():
    global PLAYING_INDEX
    global FOCUS_INDEX

    random_song = find_random_valid_song_in_dir()

    song_index = 0
    for i in range(len(all_songs)):
        songname = all_songs[i][2]
        if random_song == songname:
            song_index = i
    
    if random_song:
        PLAYING_INDEX = song_index
        FOCUS_INDEX = song_index

        #select_song(songdir=os.path.join(music_path,random_song)) #it actually dosnt matter which one u do
        select_song(song_index)

def seek_pos(event):
    if CURRENT_TRACKDATA != (): #make sure that there is even a song loaded
        global seek_offset

        manage_pause(True) # pause while scrubbing so nothing else fights over seek_offset 
        current_s = get_current_track_pos()

        if current_music_lenght > 0:
            seek_offset = timeline_slider.get() * (current_music_lenght / 1000)
            slider_value = current_s / (current_music_lenght / 1000)
            slider_value = max(0, min(1, slider_value)) # clamp so it can't run past the end of the track

            strtime = f"{calulate_seconds_strtime(current_s)} / {calulate_seconds_strtime(current_music_lenght//1000)}"
            
            timelime_label.configure(text=strtime)
            miniplayer_interface.timeline_details.configure(text=strtime)

        miniplayer_interface.timeline_slider.set(timeline_slider.get())

def seek_pos_miniplayer(event):
    if CURRENT_TRACKDATA != (): #make sure that there is even a song loaded
        global seek_offset

        manage_pause(True) # pause while scrubbing so nothing else fights over seek_offset 
        current_s = get_current_track_pos()

        if current_music_lenght > 0:
            seek_offset = miniplayer_interface.timeline_slider.get() * (current_music_lenght / 1000)
            slider_value = current_s / (current_music_lenght / 1000)
            slider_value = max(0, min(1, slider_value)) # clamp so it can't run past the end of the track

            strtime = f"{calulate_seconds_strtime(current_s)} / {calulate_seconds_strtime(current_music_lenght//1000)}"
            
            timelime_label.configure(text=strtime)
            miniplayer_interface.timeline_details.configure(text=strtime)

        timeline_slider.set(miniplayer_interface.timeline_slider.get())
            

#--------------------------------------------------------------------------------
#UI FUNCTIONS -------------------------------------------------------------------
#--------------------------------------------------------------------------------
def animate_open_menu(widget,start,final,use_opacity=False,time=0):
    global in_menu
    in_menu = True

    if time <= 50:
        widget.place(rely=cubic_out(time/50,start,final))
        if use_opacity:
            pywinstyles.set_opacity(widget,cubic_out(time/50,0,1))
            pywinstyles.set_opacity(bg_frame,cubic_out(time/50,0,0.8))
        time += 2
        root.after(16,lambda:animate_open_menu(widget,start,final,use_opacity,time))

def animate_close_menu(widget,start,final,use_opacity=False,time=0):
    global in_menu
    in_menu = False

    if time <= 50:
        widget.place(rely=cubic_out(time/50,start,final))
        if use_opacity:
            pywinstyles.set_opacity(widget,cubic_out(time/50,1,0))
            pywinstyles.set_opacity(bg_frame,cubic_out(time/50,0.8,0))
    time += 2
    if time > 50:
        close_focus_menus()
        pywinstyles.set_opacity(bg_frame,1)

        return
    
    root.after(16,lambda:animate_close_menu(widget,start,final,use_opacity,time))

def show_settings_menu():
    settmenu.place(relwidth=1,relheight=1,rely=1)
    settmenu.lift()

    root.after(0,lambda: animate_open_menu(settmenu,-1,0,True))

def close_focus_menus():
    bg_frame.place_forget()

    musicmenu.place_forget()
    create_directory_frame.place_forget()

    settmenu.place_forget()
    

def save_settings():
    global saved_settings

    saved_settings = {
        "scroll_speed":scroll_speed_slider.get(),
        "blur_amount": bg_blur_slider.get(),
        "use_disc":use_disc_check.get(),
        "load_imgs":use_thumbnails_check.get(),
        "console_startup":show_console_startup.get(),
        "infobar_opacity":infobar_opacity_slider.get(),
        "version":APP_VERSION,
        "openwidth_assigned":openwith_menu_check.get(),
        "volume":volume_slider.get(),
        "image_compression":thumbnail_compression.get(),
        "font":font_option_optionmenu.get(),
        "subtitles":load_subtitles_check.get(),
        "focus_animations":play_focus_animations_check.get(),

        "miniplayer_startup":miniplayer_startup_check.get(),
        "miniplayer_geometry":mini_player_geometry,
        }
    
    print(saved_settings)
    try:
        with open(settings_path, "w") as f:
            f.write(json.dumps(saved_settings))
        print("✅settings saved successfully!")
    except Exception as e:
        print("❌uh oh, couldnt save settings bc "+str(e))

def close_settings_menu():
    animate_close_menu(settmenu,0,1,True)

def tween_linear(start, end, t):
    return start + (end - start) * t


def update_preview_tracktime(event=None):
    tracklenght = current_music_lenght//1000

    current_bookmark_tracktime = tween_linear(0,tracklenght,bookmark_track.get())

    bookmark_timestamp_preview.configure(text=f"{calulate_seconds_strtime(current_bookmark_tracktime)} / {calulate_seconds_strtime(tracklenght)}")

def find_bookmark_index_from_name(name):
    for i in range(len(bookmarks)):
        current_bookmark = bookmarks[i]
        if current_bookmark['song'] == name:
            return i
    return None

def remove_timestamp(index):
    current_song = find_bookmark_index_from_name(CURRENT_TRACKDATA[2])

    bookmarks[current_song]["timestamps"].pop(index)
    bookmarks[current_song]["names"].pop(index)

    safe_save_appdata(bookmarks_path, json.dumps(bookmarks))
    reload_bookmark_manager_timestamps()
    reload_bookmarks()
    reload_bookmarks_miniplayer()

bookmark_manager_frames = [] #i hate this so much..     AND I HAATTEEE IIIIIIITTTTTT      i hate the way you make me feel.. SO ILL BREAK IITTTTT!!!!11!!!! ill break, ANYTHING THATS REAL!!!!!!
def reload_bookmark_manager_timestamps():
    for bookmark in bookmark_manager_frames:
        bookmark.destroy()
    bookmark_manager_frames.clear()  #.clear() is a mutation, no need for global declaration


    bookmark_data = find_bookmarks_from_songname(CURRENT_TRACKDATA[2])
    if bookmark_data: #if any data exists for this song
        timestamps = bookmark_data["timestamps"]

        for i in range(len(timestamps)):
            indicator = ctk.CTkButton(bookmark_track_frame,width=10,text="X",text_color="black",fg_color="white",corner_radius=3,height=25,command=lambda index=i:remove_timestamp(index),hover_color="#FF8888")
            indicator.place(relx=timestamps[i],rely=0.3) # timestamp is recorded in the slider (0-1) on the manager, and so is relx (0-1), so this becomes really easy

            bookmark_manager_frames.append(indicator) # so they can be removed later
            indicator.bind("<Enter>",lambda event,index=i:timestamp_hover(event,index,150))
            indicator.bind("<Leave>",hover_timestamp_leave)


def show_bookmark_manager():
    manage_pause(customstate=True)
    if CURRENT_TRACKDATA != ():
        global bookmark_current_s 
        bookmark_menu.place(relwidth=1,relheight=1,rely=1)
        bookmark_menu.lift()

        bookmark_target.configure(text=f" -  '{sanatize_UI_songname(CURRENT_TRACKDATA[2])}'")
        bookmark_track.set(timeline_slider.get())
      
        update_preview_tracktime()
        reload_bookmark_manager_timestamps()

        root.after(0,lambda: animate_open_menu(bookmark_menu,-1,0,True))


def close_bookmark_manager():
    root.after(0,lambda: animate_close_menu(bookmark_menu,0,1,True))

def restore_default_settings():
    global mini_player_geometry

    scroll_speed_slider.set(default_settings["scroll_speed"])
    bg_blur_slider.set(default_settings["blur_amount"])
    infobar_opacity_slider.set(default_settings["infobar_opacity"])

    use_disc_check.select() if default_settings["use_disc"] else use_disc_check.deselect()
    use_thumbnails_check.select() if default_settings["load_imgs"] else use_thumbnails_check.deselect()
    show_console_startup.select() if default_settings["console_startup"] else show_console_startup.deselect()
    openwith_menu_check.select() if default_settings["openwidth_assigned"] else openwith_menu_check.deselect()
    load_subtitles_check.select() if default_settings["subtitles"] else load_subtitles_check.deselect()
    play_focus_animations_check.select() if default_settings["focus_animations"] else play_focus_animations_check.deselect()
    miniplayer_startup_check.select() if default_settings["miniplayer_startup"] else miniplayer_startup_check.deselect()

    thumbnail_compression.set(default_settings["image_compression"])
    font_option_optionmenu.set(default_settings["font"])
    
    update_strip_thumbnails_warning()
    update_bluramount_text()
    update_infobar_opacity()
    update_scrollspeed_text()
    update_font(default_settings["font"])

    mini_player_geometry = default_settings["miniplayer_geometry"]

library_loaded = False
library_open = False
def toggle_libary_menu():
    global library_open, library_loaded, in_menu

    if not library_loaded:
        root.configure(cursor="watch")
        root.update_idletasks()
        load_song_library()
        library_loaded = True
        root.configure(cursor="arrow")

    library_open = not(library_open)

    if library_open:
            in_menu = True
            library_menu_frame.place(relheight=1,x=-250,y=0)
            bg_frame.place(relwidth=1,relheight=1)
            close.place_forget()

            bg_frame.lift()
            library_menu_frame.lift()
            library_menu_button.lift()

            library_menu_seartch.focus()

    animate_library_menu_open()

    if not library_open:
        in_menu = False
        library_menu_frame.place_forget()
        bg_frame.place_forget()
        close.place(relx=0.95,rely=0.01)

def animate_library_menu_open(time=0): #
    if time < 50:
        time += 1

        if library_open: #then play open animation
            library_menu_frame.place(x=cubic_out(time/50,-250,0),relheight=1)
            library_menu_button.place(x=cubic_out(time/50,0,250))
            pywinstyles.set_opacity(bg_frame,cubic_out(time/50,0,0.8))

        else: #then open it
            library_menu_frame.place(x=cubic_out(time/50,0,-250),relheight=1)
            library_menu_button.place(x=cubic_out(time/50,250,0))
            pywinstyles.set_opacity(bg_frame,cubic_out(time/50,0.8,0))

        root.after(8,lambda:animate_library_menu_open(time))

current_view_mode = "playlists" #playlists is the song scroller, home is recents
save_playlist_view_directory = GLOBAL_MUSIC_DIR

def find_first_song_origin(name):
    '''find the directory of the first apperance of this song (expected small dir... song.mp3)'''
    directorys = list(song_directorys.keys())
    for cdir in directorys:
        if name in song_directorys[cdir]:
            return cdir
    return None

def crop_square_image(img: Image.Image, size=120):
    width, height = img.size

    scale = max(size / width, size / height)
    new_width = int(width * scale)
    new_height = int(height * scale)

    img = img.resize((new_width, new_height), Image.LANCZOS)

    left = (new_width - size) // 2
    top = (new_height - size) // 2
    right = left + size
    bottom = top + size

    img = img.crop((left, top, right, bottom)) #ok so this is just a thing now i guess.. okay bro

    return img

def fit_image_vertically_to_frame(img:Image.Image,target_width=300) -> Image.Image: 
    width, height = img.size

    scale = target_width/width

    delta_width = round(width * scale)
    delta_height = round(height * scale)

    resized = img.resize((delta_width,delta_height))
    return resized

def round_image(image, radius):
    rounded_image = image.convert("RGBA")
    mask = Image.new("L", rounded_image.size, 0)

    draw = ImageDraw.Draw(mask)

    draw.rounded_rectangle(
        (0, 0, rounded_image.width, rounded_image.height),
        radius=radius,
        fill=255
    )
    rounded_image.putalpha(mask)
    return rounded_image

def blur_sideimage(image):
    image = image.convert("RGBA")

    w, h = image.size

    blurred = (
        image.copy()
        .resize((w // 46, h // 46))
        .resize((w, h))
    )

    # Create mask
    mask = Image.new("L", (w, h), 255)
    draw = ImageDraw.Draw(mask)

    fade_width = int(w * 0.5)

    for x in range(fade_width):
        progress = x / fade_width

        alpha = int(255 * (progress ** 5))

        draw.line((x, 0, x, h), fill=alpha)

    return Image.composite(
        image,      # original
        blurred,    # blurred
        mask
    )

def clean_directorys_from_sample(songs:list):
    results = []
    for song in songs:
        song_status = valid_audio_name(song)
        if song_status == "song":
            results.append(song)
    return results

def clear_recent_playlists(): #and everything else...
    for playlistdata in recent_playlists_widgets:
        song_image,playlist_frame,playlist_title, playlist_lenght = playlistdata

        del song_image
        playlist_frame.destroy()
        playlist_title.destroy()
        playlist_lenght.destroy()
    recent_playlists_widgets.clear()

def request_recent_playlist(dir:str):
    global RENDER_INDEX; RENDER_INDEX = 50 #i dont care
    playlists_directory_viewer(customdir=dir)

recent_playlists_widgets = [] #just so i can delete them later
def load_recent_playlists():
    recent_directorys = [] #is the TECHNIAL term for it....

    for recent_song in recent_songs:
        song_origin = find_first_song_origin(recent_song)
        if not song_origin in recent_directorys and song_origin:
            recent_directorys.append(song_origin)

    recent_directorys = recent_directorys[0:5] #is epstin- i mean einstine really dead????
 
    for i in range(len(recent_directorys)):
        current_playlist = recent_directorys[i]
        _, current_playlist_name = os.path.split(current_playlist)
        current_playlist_name = sanatize_UI_songname(current_playlist_name) #sometimes the thing can glitch out and os.path.splitext returns none...
        target_playlist_contents = clean_directorys_from_sample(song_directorys[current_playlist])
        
        random.seed(seed) 
        song_image_index = random.randint(0,len(target_playlist_contents)-1) #this makes it so that the playlist icon ONLY changes when the progam is reloaded.

        target_song_name = target_playlist_contents[song_image_index]
        song_image, _, _, _ = safeload_song(target_song_name)

        song_image = crop_square_image(song_image)

        song_image = ctk.CTkImage(song_image,size=(120,120)) #i'm running out of names... again..

        playlist_frame = ctk.CTkLabel(recent_playlists_frame,width=120,height=120,corner_radius=5,text="",image=song_image)
        playlist_frame.bind("<Button-1>",lambda event, n=current_playlist: request_recent_playlist(n))
        apply_hover_effects(playlist_frame)

        playlist_frame.place(x=10+(i*135))

        playlist_title = ctk.CTkLabel(recent_playlists_frame,text=truncate_string(current_playlist_name,18), font=(GLOBAL_FONT,10,"normal"))
        playlist_title.place(x=19+(i*135),y=120)

        playlist_lenght = ctk.CTkLabel(recent_playlists_frame,text=f"{len(target_playlist_contents)} Song{"s" if len(target_playlist_contents) > 1 or len(target_playlist_contents) == 0 else ""}",height=10,font=(GLOBAL_FONT,10,"normal"))
        playlist_lenght.place(x=19+(i*135),y=139)

        recent_playlists_widgets.append((song_image,playlist_frame,playlist_title, playlist_lenght))

        random.seed(time.time()) #uh cave jhonson here again... yeah it just works.



def home_directory_viewer():
    #i have a theory-   a song theory.... AAAHHHHHHHHHHHHHHHHHHHHHH

    #ok but fr though i think we can determine the recent playlists without needing
    #to store them somewhere else... lemme think about this for a second

    #done.     and yes, you can do that. so let do it!!1!!!1!! OKOK!

    #ok back here for a second, here is now we gonna choose the image- we make a seed random each time we open teh program...
    #when we choose a random image based off of the name. im thinking maybe like the lenght

    global PLAYING_INDEX, FOCUS_INDEX, GLOBAL_MUSIC_DIR, current_view_mode, save_playlist_view_directory

    if current_view_mode != "home":
        save_playlist_view_directory = GLOBAL_MUSIC_DIR #save for later when the playlist viewer is relaoded, we save where we were
        current_view_mode = "home"

        GLOBAL_MUSIC_DIR = music_path #root dir, prevents backreading, also, i forget to mention this but even since my swtich to vs, i really like the color of constants.. (it just needs to be fully capitolized...) 
        PLAYING_INDEX = None #havent touched this one in a LONNNNNGGG time...
        FOCUS_INDEX = 0

        library_menu_button.configure(state="disabled", image=None)
        add_music_butt.configure(state="disabled")
        home_view_button.configure(fg_color="#4D4D4D")
        directory_view_button.configure(fg_color="#000000")
        home_ui.place_homeframe(homeframe)

        opacity = 1
        pywinstyles.set_opacity(song_title_frame,opacity)
        pywinstyles.set_opacity(library_menu_button,opacity)
        pywinstyles.set_opacity(directory_view_frame,opacity)

        #reload recent playlists
        clear_recent_playlists()
        load_recent_playlists()

        #recent songs
        #compile all_songs to be recent_songs, but the format should stay the same, theyre just rendered differently...
        all_songs.clear()

        for songname in recent_songs[0:24]:
            audio_status = valid_audio_name(songname)

            if audio_status == "dir":
                all_songs.append((Image.new("RGBA",size=(1,1)),None,songname,""))
            elif audio_status == "song":
                all_songs.append(safeload_song(songname))

        reload_recents_directory_ui() #dont use regular GLOBAL_MUSIC_DIR
        songframe_option_button.place_forget()


def playlists_directory_viewer(customdir=None):
    global current_view_mode, GLOBAL_MUSIC_DIR, PLAYING_INDEX, RENDER_INDEX, FOCUS_INDEX

    if current_view_mode != "playlists":
        current_view_mode = "playlists"
        update_infobar_opacity()
        homeframe.place_forget()
        library_menu_button.configure(state="normal", image=library_menu_image)
        add_music_butt.configure(state="normal")

        clear_recent_playlists()
        for songframe in recent_frames:
            songframe.destroy()

        home_view_button.configure(fg_color="#000000")
        directory_view_button.configure(fg_color="#4D4D4D")

        if customdir: #used for when a playlist is requested from home menu
            GLOBAL_MUSIC_DIR = customdir
        else:
            GLOBAL_MUSIC_DIR = save_playlist_view_directory

        PLAYING_INDEX = None
        FOCUS_INDEX = 0
        RENDER_INDEX = 100

        reload_current_directory_ui()

def open_appdata_song_dir():
    os.startfile(music_path)


external_import_menu = ctk.CTkFrame(root,border_width=1)

external_menu_close = ctk.CTkButton(external_import_menu,text="❌",fg_color="#2A2A2A",width=30,hover_color="#3C3C3C",command=lambda:animate_close_menu(external_import_menu,0.1,1,True))
external_menu_close.place(relx=0.93,rely=0.02)

external_menu_title = ctk.CTkLabel(external_import_menu,text="Import External File",font=(GLOBAL_FONT,18,"bold"))
external_menu_title.place(relx=0.02,rely=0.02)

external_details_frame = ctk.CTkFrame(external_import_menu,fg_color="#1C1C1C")
external_details_frame.place(relx=0.05,relwidth=0.9,rely=0.2,relheight=0.6)

external_song_imagelabel = ctk.CTkLabel(external_details_frame,text="",fg_color="#101010",width=100,height=100,corner_radius=5)
external_song_imagelabel.place(relx=0.02,rely=0.05)

external_song_songtitle = ctk.CTkEntry(external_details_frame,placeholder_text="Song Title",font=(GLOBAL_FONT,19,"bold"),width=300,border_width=1,border_color="#949A9F")
external_song_songtitle.place(relx=0.02,rely=0.05,x=115)
external_song_songauthor = ctk.CTkLabel(external_details_frame,text="songauthor",font=(GLOBAL_FONT,13,"bold"))
external_song_songauthor.place(relx=0.02,rely=0.2,x=115)
external_song_path = ctk.CTkLabel(external_details_frame,text="songpath",font=(GLOBAL_FONT,13,"bold"))
external_song_path.place(relx=0.02,rely=0.3,x=115)

external_song_import_feedback = ctk.CTkLabel(external_details_frame,text="",font=(GLOBAL_FONT,13,"bold"),text_color="red")
external_song_import_feedback.place(relx=0.02,rely=0.4,x=115)

external_song_add_to_cdir_check = ctk.CTkCheckBox(external_import_menu,text="Add to Current Directory")
external_song_add_to_cdir_check.place(relx=0.05,rely=0.85)
external_song_add_to_cdir_check.select()

external_song_import_youtube_button = ctk.CTkButton(external_import_menu,text="Import",border_width=1,fg_color="#2B2B2B",hover_color="#1C1B1B")
external_song_import_youtube_button.place(relx=0.7,rely=0.85)

external_import_menu.place(relx=0.1,relwidth=0.8,rely=1,relheight=0.8)

def import_external_song(path):
    name = external_song_songtitle.get()
    validity_status = valid_audio_name(name) #yes this is a word apparently
    if validity_status == "song":
        if all_songs == []:
            kickstart_song_systems()

        external_song_import_feedback.configure(text="")
        if name.strip() == "":
            external_song_import_feedback.configure(text="Song name cannot be empty.")
        else:    
            _, tail = os.path.splitext(path)
            fullname = name + tail

            try:
                shutil.copy(path,os.path.join(music_path,fullname))

            except Exception as e:
                external_song_import_feedback.configure(text=f"An error occurred: \n{e}")
                return

            lw_add_song(fullname,external_song_add_to_cdir_check.get())
            animate_close_menu(external_import_menu,0.1,1,True)
            
    else:
        mb.showerror("Unsupported Media type",f"I'm really sorry, but Placeify does not yet provide support for a {os.path.splitext(name)[1]} filetype yet!")
        return #this shouldn't happen since the openwith menu should only appear for the valid song types


def open_import_menu(path:str): #called from mutinstance callback
    root.focus_force()

    if path == "ping":
        return

    if os.path.exists(path):
        root.focus_force()
        root.attributes("-topmost",True)
        root.attributes("-topmost",False)

        songname = os.path.splitext(os.path.basename(path))[0]
        song = safeload_song(path,usedir=True)

        external_song_image = ctk.CTkImage(crop_square_image(song[0],size=100),size=(100,100))
        external_song_imagelabel.configure(image=external_song_image)

        external_song_songtitle.delete(0,ctk.END)
        external_song_songtitle.insert(ctk.END,songname)

        external_song_songauthor.configure(text=song[3])
        external_song_path.configure(text=path)

        external_song_import_youtube_button.configure(command=lambda:import_external_song(path))

        bg_frame.place(relwidth=1,relheight=1)
        close.place_forget()

        bg_frame.lift()
        external_import_menu.lift()
        animate_open_menu(external_import_menu,-1,0.1,True)
    else:
        mb.showerror("Non-existant File", f"The file '{path}' No longer exists.")

def clear_recent_songs():
    recent_songs.clear()
    

    clear_recent_playlists()
    for songframe in recent_frames:
        songframe.destroy()

def hover_song_creator_text(event):
    creator = song_creator_text.cget("text") 
    if creator != "":
        root.configure(cursor="hand2")
        song_creator_text.configure(font=song_creator_underlined_font)

def leave_song_creator_text(event):
    creator = song_creator_text.cget("text") 
    if creator != "":
        root.configure(cursor="arrow")
        song_creator_text.configure(font=song_creator_reg_font)

def close_co_menu():
    random.seed(time.time())
    animate_close_menu(co_backframe, 0, 1, True)

co_songframes = []
def clear_co_songframes():
    for frame in co_songframes:
            frame.destroy()

def select_top_song(event=None):
    if current_top_co_song:
        select_song(songdir=os.path.join(music_path,current_top_co_song["name"]), replay_prevention=True)


current_top_co_song = None
def co_menu(event=None, custom_creator=None):
    global current_top_co_song
    clear_co_songframes()

    if custom_creator:
        creator = custom_creator
    else:
        creator = get_creator_by_songname(CURRENT_TRACKDATA[2])
        
    if creator != "":
        creator_title_label.configure(text=" "+creator)

        creator_songs = []
        for song in library_data:
            lib_creator = song["uploader"]
            if creator in lib_creator:
                creator_songs.append(song)

        
        creator_count_lenght = len(creator_songs)
        print(creator_count_lenght)
        print(creator_count_lenght >= 1)
        if creator_count_lenght >= 1:
            top_song = max(creator_songs,key=lambda song: song["playback"])
            current_top_co_song = top_song #saved for later
            creator_count_label.configure(text=f"   {creator_count_lenght} Song{"s" if creator_count_lenght > 1 else ""}")

            random.seed(seed)
            creator_representation = random.choice(creator_songs)["name"]

            songimage = safeload_song(creator_representation)[0]
            songimage = fit_image_vertically_to_frame(songimage,700)
            songimage = strip_songframe_image(songimage,700,100)
            top_songimage = safeload_song(top_song["name"])[0]
            top_songimage = crop_square_image(top_songimage,120)
            top_songimage = round_image(top_songimage,12)

            ctkimage = ctk.CTkImage(songimage,size=songimage.size)
            top_ctkimage = ctk.CTkImage(top_songimage,size=top_songimage.size)
            creator_bg_label.configure(image=ctkimage)
            co_top_song_imagelabel.configure(image=top_ctkimage)

            co_top_song_title_label.configure(text=truncate_string(sanatize_UI_songname(top_song["name"]),30))
            co_top_song_playcount.configure(text="Playback Count: "+str(top_song["playback"]))
            
            for song in creator_songs:
                song_name = song["name"]
                songframe = ctk.CTkButton(co_scrollframe,text=sanatize_UI_songname(song_name),anchor="w", fg_color="#1A1A1A", hover_color="#101010", font=(GLOBAL_FONT, 14,"bold"), command=lambda n=song_name: select_song(songdir=os.path.join(music_path,n), replay_prevention=True))
                songframe.pack(padx=5,fill="x", pady=3)

                co_songframes.append(songframe)
            co_scrollframe._parent_canvas.yview_moveto(0)

            reset_menu_layers()

            co_backframe.place(relwidth=1,relheight=1)
            animate_open_menu(co_backframe, -1, 0, True)

#creator only menu:

co_backframe = ctk.CTkFrame(root, corner_radius=0, fg_color="#000000", bg_color="green") #used to prevent opacity affecting images, any color EXCEPT #000000, prefereably something closer to blend in.
co_frame = ctk.CTkFrame(co_backframe, corner_radius=0, fg_color="#1E1E1E")
co_frame.place(relwidth=1,relheight=1)

creator_bg_label = ctk.CTkLabel(co_frame, text="", font=(GLOBAL_FONT, 26,"bold"),height=100)
creator_bg_label.pack(fill="x")

close_co_button = ctk.CTkButton(co_frame, text=" < Back ", bg_color="#010203",fg_color="#161616", corner_radius=8, font=(GLOBAL_FONT,15,"bold"),hover_color="#2F2F2F",width=60, command=close_co_menu)
close_co_button.place(x=10,y=10)
pywinstyles.set_opacity(close_co_button,color="#010203")

creator_title_label = ctk.CTkLabel(co_frame, text="creator", font=(GLOBAL_FONT, 35,"bold"), anchor="sw", bg_color="#090909",width=700)
creator_title_label.pack(fill="x", pady=(0,0))
creator_count_label = ctk.CTkLabel(co_frame, text="count", font=(GLOBAL_FONT, 13,"normal"), anchor="sw",height=15,bg_color="#090909",width=700)
creator_count_label.pack(fill="x", pady=(0,0))

co_scrollframe = ctk.CTkScrollableFrame(co_frame, width=250,height=210)
co_scrollframe.place(y=170,x=400)

co_top_song_imagelabel = ctk.CTkLabel(co_frame,text="",width=120,height=120, image=None)
co_top_song_imagelabel.place(y=190,x=45)

apply_hover_effects(co_top_song_imagelabel)
co_top_song_imagelabel.bind("<Button-1>", select_top_song)

co_top_song_label = ctk.CTkLabel(co_frame,text="Top Song",font=(GLOBAL_FONT,21,"bold"))
co_top_song_label.place(y=190,x=175)
co_top_song_title_label = ctk.CTkLabel(co_frame,text="songname",font=(GLOBAL_FONT,13,"normal"))
co_top_song_title_label.place(y=215,x=175)
co_top_song_playcount = ctk.CTkLabel(co_frame,text="playcount",font=(GLOBAL_FONT,13,"normal"),height=14)
co_top_song_playcount.place(y=240,x=175)

#-----------------------------------------------------------------------
#UI ELEMENTS-----------------------------------------------------------------------
#-----------------------------------------------------------------------
bgimage = ctk.CTkImage(Image.new("RGB",size=(1,1)),size=(1,1))
bglabel = ctk.CTkLabel(root,image=bgimage,text="")
bglabel.place(relwidth=1,relheight=1,x=0,y=0)

bottom_options_bar = ctk.CTkFrame(root,width=300,height=35,corner_radius=8,border_width=2,fg_color="#2B2B2B",background_corner_colors=("#474747","#242424","#474747","#474747"))
bottom_options_bar.place(relx=-0.02,rely=0.86)
pywinstyles.set_opacity(bottom_options_bar,1,"#242424")

bottom_timeline_bar = ctk.CTkFrame(root,width=400,height=35,corner_radius=8,border_width=2,fg_color="#2B2B2B",background_corner_colors=("#474747","#242424","#474747","#474747"))
bottom_timeline_bar.place(relx=-0.02,rely=0.93)
pywinstyles.set_opacity(bottom_timeline_bar,1,"#242424")


song_title_frame = ctk.CTkFrame(root,fg_color="#000000",corner_radius=0,height=69,width=525)
song_title_frame.place(x=30,y=0)

song_title_text = ctk.CTkLabel(song_title_frame,font=(GLOBAL_FONT,35,"bold"),text="",anchor="w")
song_title_text.place(relx=0,rely=0,x=2,relwidth=1)

song_creator_reg_font = ctk.CTkFont(family=GLOBAL_FONT, size=16, weight="bold") #yeah i do need to update this when we change the font, but tbh idgaf 💔
song_creator_underlined_font = ctk.CTkFont(family=GLOBAL_FONT, size=16, weight="bold", underline=True)

song_creator_text = ctk.CTkLabel(song_title_frame,font=song_creator_reg_font,text="",anchor="w")
song_creator_text.place(relx=0,y=41,x=2,relwidth=1)

song_creator_text.bind("<Enter>", hover_song_creator_text)
song_creator_text.bind("<Leave>", leave_song_creator_text)
song_creator_text.bind("<Button-1>", co_menu)

directory_view_frame = ctk.CTkFrame(root,fg_color="#000000",height=69,corner_radius=0)
directory_view_frame.place(relx=0.75,rely=0,x=30,relwidth=0.25)
directory_view_frame.propagate(False)

home_view_button = ctk.CTkButton(directory_view_frame,text="Home",fg_color="#000000",hover_color="#232323",width=95,height=20,command=home_directory_viewer)
home_view_button.place(x=10,y=10)
directory_view_button = ctk.CTkButton(directory_view_frame,text="Playlists",fg_color="#4D4D4D",hover_color="#232323",width=95,height=20,command=playlists_directory_viewer)
directory_view_button.place(x=10,y=37)

library_menu_image = ctk.CTkImage(Image.open(resource_path("assets/libarary_menu.png")), size=(16,16))
library_menu_button = ctk.CTkButton(root,corner_radius=0,text="",image=library_menu_image,width=30,fg_color="#000000",height=69,hover_color="#2B2B2B",command=toggle_libary_menu)
library_menu_button.place(x=0,y=0)

homeframe, recent_songs_frame, recent_playlists_frame, recent_clear_button = home_ui.main(root,GLOBAL_FONT)
recent_clear_button.configure(command=clear_recent_songs)

loading_progress = ctk.CTkProgressBar(root,corner_radius=0,progress_color="#F36629",fg_color="#000000",height=5) #about as orange as orange can get lol
###---------------------------------------------------------------------------------
###BOTTOM OPTIONS BAR:  ------------------------------------------------------------------------

seek_previous_song_image = ctk.CTkImage(Image.open(resource_path("assets/previous_focus.png")), size=(14,14))
seek_previous_song_butt = ctk.CTkButton(bottom_options_bar,text="",image=seek_previous_song_image,fg_color="#2B2B2B",hover_color="#1a1a1a",width=5,command=skip_backwards_song)
seek_previous_song_butt.place(relx=0.12,rely=0.05)

seek_next_song_image = ctk.CTkImage(Image.open(resource_path("assets/next_focus.png")), size=(14,14))
seek_next_song_butt = ctk.CTkButton(bottom_options_bar,text="",image=seek_next_song_image,fg_color="#2B2B2B",hover_color="#1a1a1a",width=5,command=skip_next_song)
seek_next_song_butt.place(relx=0.195,rely=0.05)

random_song_butt_image = ctk.CTkImage(Image.open(resource_path("assets/shuffle v2.png")), size=(14,14))
random_song_butt = ctk.CTkButton(bottom_options_bar,text="",fg_color="#2B2B2B",hover_color="#1a1a1a",width=5,command=random_song,image=random_song_butt_image)
random_song_butt.place(relx=0.27,rely=0.05)

restart_song_image = ctk.CTkImage(Image.open(resource_path("assets/restart.png")), size=(14,14))
restart_song_button = ctk.CTkButton(bottom_options_bar,fg_color="#2B2B2B",text="",hover_color="#1a1a1a",image=restart_song_image,width=5,command=restart_current_song)
restart_song_button.place(relx=0.345,rely=0.05)

bookmark_manager_image = ctk.CTkImage(Image.open(resource_path("assets/bookmark.png")), size=(14,14))
bookmark_manager_button = ctk.CTkButton(bottom_options_bar,fg_color="#2B2B2B",text="",hover_color="#1a1a1a",image=bookmark_manager_image,width=5,command=show_bookmark_manager)
bookmark_manager_button.place(relx=0.505,rely=0.05)

settings_button = ctk.CTkButton(bottom_options_bar,fg_color="#2B2B2B",hover_color="#1a1a1a",text="⚙️",width=25,command=show_settings_menu,height=15,font=(GLOBAL_FONT,15,"bold"))
settings_button.place(relx=0.59,rely=0.05)

after_song_mode = ctk.CTkOptionMenu(bottom_options_bar,values=("Shuffle","Loop","Next","Wait"),fg_color="#1a1a1a",dropdown_fg_color="#1a1a1a",button_color="#1a1a1a",button_hover_color="#333333",font=(GLOBAL_FONT,13,"normal"))
after_song_mode.place(relx=0.7,relwidth=0.29,rely=0.09,relheight=0.67)

###---------------------------------------------------------------------------------
###BOTTOM TIMELINE BAR---------------------------------------------------------------------------------

pause_butt = ctk.CTkButton(bottom_timeline_bar,text="▶️",fg_color="#2B2B2B",hover_color="#1a1a1a",width=5,command=manage_pause)
pause_butt.place(relx=0.04,rely=0.05)

timeline_slider = ctk.CTkSlider(bottom_timeline_bar,command=seek_pos)
timeline_slider.place(relx=0.1,rely=0.2,relwidth=0.7)
timeline_slider.set(0)

timelime_label = ctk.CTkLabel(bottom_timeline_bar,fg_color="transparent",text="",font=(GLOBAL_FONT,12,"bold"))
timelime_label.place(relx=0.79,rely=0.05,relwidth=0.2)
timeline_slider.lift()

subtitles = sub.SubUI(root)

def export_song_directorys():
    export_target = fd.askdirectory(mustexist=True,title="Select Export Location").replace("\\","/")

    if export_target:
        mixer.music.stop()
        mixer.music.unload()

        export_directorys = list(song_directorys.keys())
        export_directorys = sorted(export_directorys, key=len)

        safe_mkdir(os.path.join(export_target,"music"))
        for cdir in export_directorys:
            cdir = cdir.replace(placeify_path,"").replace("\\","/").lstrip("/")
            target_export_directory = os.path.join(export_target,cdir)

            safe_mkdir(target_export_directory)

        for cdir in export_directorys:
            cdir_songs = song_directorys[cdir]

            cdir = cdir.replace(placeify_path,"").replace("\\","/").lstrip("/")
            target_export_directory = os.path.join(export_target,cdir)
            
            for song in cdir_songs:
                source_location = os.path.join(music_path,song)
                export_location = os.path.join(target_export_directory,song)

                audio_status = valid_audio_name(song)
                if audio_status == "song":
                    try:
                        shutil.copy(source_location,export_location)
                    except:
                        pass


def get_all_descendants(parent): #weird but ok
    all_widgets = []
    for child in parent.winfo_children():
        all_widgets.append(child)
        all_widgets.extend(get_all_descendants(child))
    return all_widgets



###---------------------------------------------------------------------------------
###SETTINGS MENU---------------------------------------------------------------------------------
def update_scrollspeed_text(event=None):
    scroll_speed_title.configure(text=f"Scroll Interpolation: {round(scroll_speed_slider.get()*100)}")
def update_bluramount_text(event=None):
    bg_blur_title.configure(text=f"BG Blur Amount: {round(bg_blur_slider.get()*100)}")
def update_infobar_opacity(event=None):
    opacity = round(infobar_opacity_slider.get()*100,2)
    infobar_opacity_title.configure(text=f"Info Bar Opacity: {opacity}")
    
    pywinstyles.set_opacity(song_title_frame,opacity)
    pywinstyles.set_opacity(library_menu_button,opacity)
    pywinstyles.set_opacity(directory_view_frame,opacity)
def update_font(event=None):
    global GLOBAL_FONT
    GLOBAL_FONT = event

    all_widgets = get_all_descendants(root)
    for w in all_widgets:
        if type(w) == tkinter.Label:
            f = tkfont.Font(font=w.cget("font"))
            try:
                size = f.actual()["size"]
                weight = f.actual()["weight"]
                
                w.configure(font=(event,size,weight))
            except Exception as e:
                pass
update_font(safe_settings_grab("font"))

def set_volume_slider(event=None):
    volume = volume_slider.get()

    mixer.music.set_volume(volume)
    miniplayer_interface.volume_slider.set(volume)

def set_volume_from_miniplyer(event=None):
    volume = miniplayer_interface.volume_slider.get()

    mixer.music.set_volume(volume)
    volume_slider.set(volume)

settmenu = ctk.CTkFrame(root,bg_color="#333333", corner_radius=0)

setting_tabview = ctk.CTkTabview(master=settmenu, bg_color="#333333") # i dont actually know how to use this, but the docs were pretty simple, so...
setting_tabview.pack(fill=ctk.BOTH)

version_label = ctk.CTkLabel(settmenu, text=f"version: {APP_VERSION}R", text_color="#666666", bg_color="#333333")
version_label.place(x=15,y=10)

setting_tabview.add("UI")  
setting_tabview.add("Customization") 
setting_tabview.add("Privacy")
setting_tabview.add("Data")
setting_tabview.add("Experimental")
setting_tabview.set("UI")  

experimental_tab_button = setting_tabview._segmented_button._buttons_dict["Experimental"]
experimental_tab_button.configure(fg_color="#FF6200") #it only works once... are we fr rn?
experimental_tab_button.bind("<Leave>", lambda e, :experimental_tab_button.configure(fg_color="#FF6200"))

ui_setting_frame = ctk.CTkScrollableFrame(setting_tabview.tab("UI"), border_width=1, height=350)
ui_setting_frame.pack(padx=5,pady=5,fill=ctk.BOTH)

customization_setting_frame = ctk.CTkScrollableFrame(setting_tabview.tab("Customization"), border_width=1, height=350)
customization_setting_frame.pack(padx=5,pady=5,fill=ctk.BOTH)

privacy_setting_frame = ctk.CTkScrollableFrame(setting_tabview.tab("Privacy"), border_width=1, height=350)
privacy_setting_frame.pack(padx=5,pady=5,fill=ctk.BOTH)

data_setting_frame = ctk.CTkScrollableFrame(setting_tabview.tab("Data"), border_width=1, height=350)
data_setting_frame.pack(padx=5,pady=5,fill=ctk.BOTH)

experimental_setting_frame = ctk.CTkScrollableFrame(setting_tabview.tab("Experimental"), border_width=1, height=350)
experimental_setting_frame.pack(padx=5,pady=5,fill=ctk.BOTH)

close_settings_menu_butt = ctk.CTkButton(settmenu,text="❌",fg_color="#191919",hover_color="grey",bg_color="#333333",width=20,command=close_settings_menu)
restor_default_settings_butt = ctk.CTkButton(settmenu,text="Restore Defaults",fg_color="#191919",hover_color="grey",bg_color="#333333",width=20,command=restore_default_settings)

close_settings_menu_butt.place(relx=0.95,rely=0.023)
restor_default_settings_butt.place(relx=0.78,rely=0.023)

####### ui

ui_title = ctk.CTkLabel(ui_setting_frame,text="Visibility and UI",font=(GLOBAL_FONT,28,"bold"))
ui_title.pack(anchor="w",pady=2)

settings_separator = ctk.CTkFrame(ui_setting_frame,width=650,height=2,fg_color="#666666")
settings_separator.pack(padx=10,pady=(0,15))

scroll_speed_title = ctk.CTkLabel(ui_setting_frame,text=f"Scroll Interpolation: {8}",font=(GLOBAL_FONT,19,"normal"))
scroll_speed_title.pack(anchor="w")

scroll_speed_slider = ctk.CTkSlider(ui_setting_frame,width=600,command=update_scrollspeed_text,from_=0, to=0.20)
scroll_speed_slider.pack(anchor="w")
scroll_speed_slider.set(safe_settings_grab("scroll_speed"))

infobar_opacity_title = ctk.CTkLabel(ui_setting_frame,text=f"Info Bar Opacity: {0}",font=(GLOBAL_FONT,19,"normal"))
infobar_opacity_title.pack(anchor="w")

infobar_opacity_slider = ctk.CTkSlider(ui_setting_frame,width=600,command=update_infobar_opacity,from_=0, to=0.01)
infobar_opacity_slider.pack(anchor="w")
infobar_opacity_slider.set(safe_settings_grab("infobar_opacity"))

bg_blur_title = ctk.CTkLabel(ui_setting_frame,text=f"BG Blur Amount: {25}",font=(GLOBAL_FONT,19,"normal"))
bg_blur_title.pack(anchor="w")

bg_blur_slider = ctk.CTkSlider(ui_setting_frame,width=600,command=update_bluramount_text,from_=0.01, to=0.35)
bg_blur_slider.pack(anchor="w")
bg_blur_slider.set(safe_settings_grab("blur_amount"))

def update_strip_thumbnails_warning(event=None):
    global saved_settings
    saved_settings["image_compression"] = thumbnail_compression.get() #i lowk forgot how i did this before but i mean both work soooo
    if safe_settings_grab("load_imgs"):
        if thumbnail_compression.get() == "Strip Images":
            stip_thumbnails_info_text.configure(text="Crop images to only visible parts.\nLoading will take longer. However, more memory will be saved.")
            stip_thumbnails_info_title.configure(text="Memory Saver", text_color="#58FF3E")
        elif thumbnail_compression.get() == "Fit Resize":
            stip_thumbnails_info_text.configure(text="Downscale images to fit the songframe.\nLoading will take longer. However, more memory will be saved.")
            stip_thumbnails_info_title.configure(text="Memory Saver", text_color="#58FF3E")
        else:
            stip_thumbnails_info_text.configure(text="No compression. Fastest loading, however the most memory is used here.")
            stip_thumbnails_info_title.configure(text="Preformance Mode", text_color="#FFF93E")
    else:
        stip_thumbnails_info_text.configure(text="Thumbnails are disabled, fastest loading and lowest memory consumption.")
        stip_thumbnails_info_title.configure(text="Thumbnails Disabled", text_color="#FF413E")

compression_title = ctk.CTkLabel(ui_setting_frame,text=f"Compression Method",font=(GLOBAL_FONT,19,"normal"))
compression_title.pack(anchor="w")

thumbnail_compression = ctk.CTkOptionMenu(ui_setting_frame,fg_color="#191919",values=["Strip Images","Fit Resize", "None"],font=(GLOBAL_FONT,19,"normal"),command=update_strip_thumbnails_warning,width=780,button_color="#515151",button_hover_color="#343434")
thumbnail_compression.pack(anchor="w",pady=10)
if safe_settings_grab("image_compression"):
    thumbnail_compression.set(safe_settings_grab("image_compression"))

strip_thumbnails_info_frame = ctk.CTkFrame(ui_setting_frame,fg_color="#191919",width=680,height=75) #i am currently stuck listening to theese damn youtube ads while i fix my own music app.
strip_thumbnails_info_frame.pack()

stip_thumbnails_info_title = ctk.CTkLabel(strip_thumbnails_info_frame,text="undetermined",font=(GLOBAL_FONT,16,"bold"))
stip_thumbnails_info_title.place(x=10,y=2)

stip_thumbnails_info_text = ctk.CTkLabel(strip_thumbnails_info_frame,text="undetermined",font=(GLOBAL_FONT,16,"normal"),justify="left")
stip_thumbnails_info_text.place(x=10,y=28)

update_strip_thumbnails_warning()

##################################################
###########customization
###################################################

customization_title = ctk.CTkLabel(customization_setting_frame,text="Customization",font=(GLOBAL_FONT,28,"bold"))
customization_title.pack(anchor="w",pady=2)

settings_separator = ctk.CTkFrame(customization_setting_frame,width=650,height=2,fg_color="#666666")
settings_separator.pack(padx=10,pady=(0,15))

customization_info = ctk.CTkLabel(customization_setting_frame,text=f"Customize how labels look and behave. Special characters may depend on the selected font. \nSome changes take effect after restarting.",font=(GLOBAL_FONT,13,"normal"),justify="left")
customization_info.pack(anchor="w",padx=2)

font_option_title = ctk.CTkLabel(customization_setting_frame,text=f"Global Font:",font=(GLOBAL_FONT,19,"bold"))
font_option_title.pack(anchor="w",pady=(10,2), padx=2)

all_fonts = list(tkfont.families())
all_fonts.sort()

font_option_optionmenu = ctk.CTkOptionMenu(customization_setting_frame,fg_color="#191919",values=all_fonts,font=(GLOBAL_FONT,19,"normal"),command=update_font,width=780,button_color="#515151",button_hover_color="#343434")
font_option_optionmenu.pack(anchor="w",pady=4, padx=2)
font_option_optionmenu.set(safe_settings_grab("font"))

##################################################
########### privacy - not really,  i dont have a better name..
###################################################

privacy_title = ctk.CTkLabel(privacy_setting_frame,text="Privacy",font=(GLOBAL_FONT,28,"bold"))
privacy_title.pack(anchor="w",pady=2)

settings_separator = ctk.CTkFrame(privacy_setting_frame,width=650,height=2,fg_color="#666666")
settings_separator.pack(padx=10,pady=(0,15))

def notify_disc_restart():
    if safe_settings_grab("use_disc") != use_disc_check.get():
        use_disc_check.configure(text="Use Discord Rich Presence *requires restart to take effect")
    else:
        use_disc_check.configure(text="Use Discord Rich Presence")

use_disc_check = ctk.CTkCheckBox(privacy_setting_frame,text=f"Use Discord Rich Presence",font=(GLOBAL_FONT,19,"normal"),command=notify_disc_restart)
use_disc_check.pack(anchor="w",pady=2)
if safe_settings_grab("use_disc"):
    use_disc_check.select()

def use_thumbnails_update():
    global saved_settings
    saved_settings["load_imgs"] = use_thumbnails_check.get()
    update_strip_thumbnails_warning()

use_thumbnails_check = ctk.CTkCheckBox(privacy_setting_frame,text=f"Load Thumbnails",font=(GLOBAL_FONT,19,"normal"), command=use_thumbnails_update)
use_thumbnails_check.pack(anchor="w",pady=2)
if safe_settings_grab("load_imgs"):
    use_thumbnails_check.select()

show_console_startup = ctk.CTkCheckBox(privacy_setting_frame,text=f"Open Console on startup",font=(GLOBAL_FONT,19,"normal"))
show_console_startup.pack(anchor="w",pady=2)
if safe_settings_grab("console_startup"):
    show_console_startup.select()

play_focus_animations_check = ctk.CTkCheckBox(privacy_setting_frame,text=f"Play Focus Animations",font=(GLOBAL_FONT,19,"normal"))
play_focus_animations_check.pack(anchor="w",pady=2)
if safe_settings_grab("focus_animations"):
    play_focus_animations_check.select()

load_subtitles_check = ctk.CTkCheckBox(privacy_setting_frame,text=f"Load Subtitles",font=(GLOBAL_FONT,19,"normal"))
load_subtitles_check.pack(anchor="w")
if safe_settings_grab("subtitles"):
    load_subtitles_check.select()

update_bluramount_text()
update_scrollspeed_text()
update_infobar_opacity()


#THEMES!!!! - actually- no. im too lazy for that rn.. i mean.. who REALLY needs those anyways?
#setting_title_separator = ctk.CTkFrame(settmenu,width=650,height=2,fg_color="#666666")
#setting_title = ctk.CTkLabel(settmenu,text="Themes",font=(GLOBAL_FONT,28,"normal"))
#setting_title.pack(anchor="w",pady=(25,9))

##################################################
########### data management
###################################################

setting_title = ctk.CTkLabel(data_setting_frame,text="Data Management",font=(GLOBAL_FONT,28,"bold"))
setting_title.pack(anchor="w",pady=2)

settings_separator = ctk.CTkFrame(data_setting_frame,width=650,height=2,fg_color="#666666")
settings_separator.pack(padx=10,pady=(0,15))

yt_location_title = ctk.CTkLabel(data_setting_frame,text="Download Location:")
yt_location_title.pack(anchor="w")

yt_location_entry = ctk.CTkEntry(data_setting_frame,border_width=1,width=650)
yt_location_entry.pack(anchor="w")
yt_location_entry.insert(ctk.END,f"/{music_path}")
yt_location_entry.configure(state="disabled")

yt_output_dir_button = ctk.CTkButton(yt_location_entry,text="📂",width=15,border_width=1,border_color="#565B5E",fg_color="#343638",hover_color="#1a1a1a",bg_color="#565B5E",command=open_appdata_song_dir)
yt_output_dir_button.place(relx=1,rely=0,x=-26)

export_song_directorys_button = ctk.CTkButton(data_setting_frame,text="Export Data",fg_color="#2B2B2B",hover_color="#212121",border_width=1,command=export_song_directorys)
export_song_directorys_button.pack(anchor="w",pady=5)

export_song_directorys_button = ctk.CTkButton(data_setting_frame,text="Rebuild Library Index",fg_color="#2B2B2B",hover_color="#212121",border_width=1,command=lambda:build_library_index(create_anyways=True))
export_song_directorys_button.pack(anchor="w",pady=5)

#import_song_button = ctk.CTkButton(settmenu,text="Import Song",fg_color="#2B2B2B",hover_color="#212121",border_width=1,command=None)
#import_song_button.pack(anchor="w",pady=5)

##################################################
###########  experimental oohhh
###################################################

experimental_title = ctk.CTkLabel(experimental_setting_frame,text="Experimental",font=(GLOBAL_FONT,28,"bold"))
experimental_title.pack(anchor="w",pady=2)

settings_separator = ctk.CTkFrame(experimental_setting_frame,width=650,height=2,fg_color="#666666")
settings_separator.pack(padx=10,pady=(0,15))

def openwith_menu_assignment_update():
    if openwith_menu_check.get():
        changelogs.register_open_with(get_exe_path())
    else:
        changelogs.unregister_open_with(get_exe_path())

openwith_menu_check = ctk.CTkCheckBox(experimental_setting_frame,text="Assign Placeify to 'Open With' Menu",font=(GLOBAL_FONT,19,"normal"),command=openwith_menu_assignment_update)
openwith_menu_check.pack(anchor="w",pady=5)
if safe_settings_grab("openwidth_assigned"):
    openwith_menu_check.select()

shortcut_maker_button = ctk.CTkButton(experimental_setting_frame,text="Create Desktop Shortcut",fg_color="#2B2B2B",hover_color="#212121",border_width=1,command=lambda:changelogs.make_shortcut(get_exe_path(),placeify_ico,"Placeify"))
shortcut_maker_button.pack(anchor="w",pady=(5,0))

mini_player_instruct_frame = ctk.CTkFrame(root, corner_radius=0)

mini_player_instruct_title = ctk.CTkLabel(mini_player_instruct_frame,text="Mini Player Setup", font=(GLOBAL_FONT, 36,"bold"))
mini_player_instruct_title.place(x=5,y=5)

mini_player_instruct_sep = ctk.CTkFrame(mini_player_instruct_frame,width=650,height=2,fg_color="#666666")
mini_player_instruct_sep.place(y=50,relwidth=0.95,relx=0.02)

mini_player_instruct_details = ctk.CTkLabel(mini_player_instruct_frame,text="A tiny window should appear. \nDrag it to your taskbar, or whereevery you want it to be!\n\nOnce you are finished, select 'Save'\nYou can disable it at any time, or set it to appear on startup in settings.", font=(GLOBAL_FONT, 14,"normal"), justify="left")
mini_player_instruct_details.place(x=5,y=65)

def save_miniplayer_geometry():
    global mini_player_geometry
    mini_player_geometry = mini_player.winfo_geometry()

    mini_player.attributes("-alpha",1)
    mini_player_dragframe.place_forget()
    mini_player_instruct_frame.place_forget()

def reset_miniplayer_geometry():
    mini_player.geometry(default_settings["miniplayer_geometry"])

reset_mini_player_geometry_button = ctk.CTkButton(mini_player_instruct_frame,text="Reset",border_width=1,fg_color="#2B2B2B",hover_color="#1C1B1B", command=reset_miniplayer_geometry)
reset_mini_player_geometry_button.place(relx=0.56,rely=0.85)

save_mini_player_geometry_button = ctk.CTkButton(mini_player_instruct_frame,text="Save",border_width=1,fg_color="#2B2B2B",hover_color="#1C1B1B", command=save_miniplayer_geometry)
save_mini_player_geometry_button.place(relx=0.77,rely=0.85)


mini_player_geometry = safe_settings_grab("miniplayer_geometry")

mini_player = ctk.CTkToplevel(root,fg_color="#050202")
mini_player.attributes("-transparentcolor","#050202")
mini_player.attributes("-topmost",True)
mini_player.overrideredirect(True)
mini_player.geometry(mini_player_geometry)
mini_player.title("Placeify Miniplayer") #you theroretically cant see this but like- if you somehow do, number one: TELL ME. how, atleast. and number two: it'll look nice

miniplayer_interface = MiniPlayerInterface(mini_player, restart_song_image, random_song_butt_image,GLOBAL_FONT) #quick stuff for handeling the whole miniplayer with a single obj!!

miniplayer_interface.pause_button.configure(command=manage_pause)
miniplayer_interface.random_button.configure(command=random_song)
miniplayer_interface.restart_button.configure(command=restart_current_song)
miniplayer_interface.timeline_slider.configure(command=seek_pos_miniplayer)

miniplayer_interface.volume_slider.configure(command=set_volume_from_miniplyer)

mini_player.bind("<space>", lambda e:manage_pause())

#dragging:
mini_player_dragframe = ctk.CTkFrame(mini_player,corner_radius=10, fg_color="#1C1C1C",border_width=1, border_color="#F57504", bg_color="#050202") #do i keep the border

mini_player_drag_miniplayer_preview = ctk.CTkFrame(mini_player_dragframe, border_width=1,border_color="#F57504", height=40, background_corner_colors=("#F57504","#F57504","#050202","#050202"))
mini_player_drag_miniplayer_preview.place(relwidth=1,y=460)

mini_player_drag_instruct = ctk.CTkLabel(mini_player_dragframe,text="Drag Me!!", font=(GLOBAL_FONT,19,"bold"))
mini_player_drag_instruct.pack(pady=20)

def mini_player_setup():
    manage_pause(True)    #we dont need to set in_menu since we're already in settings

    mini_player_instruct_frame.place(relwidth=1,relheight=1) #the one in settings
    mini_player_instruct_frame.lift()
    
    mini_player_dragframe.place(relwidth=1,relheight=1) #drag overlay
    mini_player_dragframe.lift()

    show_miniplayer_check.select()
    mini_player.deiconify() #show

    mini_player.attributes("-alpha",0.8)

def toggle_miniplayer():
    toggle = show_miniplayer_check.get()
    if toggle:
        mini_player.deiconify()
        mini_player.geometry(mini_player_geometry)

        if CURRENT_TRACKDATA: #loading subtitles
            path = os.path.join(music_path, CURRENT_TRACKDATA[2]+".vtt")
            if os.path.exists(path):
                miniplayer_interface.subtitle_renderer.import_captions(path)
                miniplayer_interface.subtitle_info.pack_forget()
            else:
                miniplayer_interface.subtitle_info.pack(fill=ctk.BOTH)
    else:
        mini_player.withdraw()

miniplayer_startup_check = ctk.CTkCheckBox(experimental_setting_frame,text="Open Mini player on startup",font=(GLOBAL_FONT,19,"normal"),command=openwith_menu_assignment_update)
miniplayer_startup_check.pack(anchor="w",pady=5)
show_miniplayer_check = ctk.CTkCheckBox(experimental_setting_frame,text="Show Mini-player",font=(GLOBAL_FONT,19,"normal"),command=toggle_miniplayer)
show_miniplayer_check.pack(anchor="w",pady=5)

configure_mini_player = ctk.CTkButton(experimental_setting_frame,text="Configure Mini Player",fg_color="#2B2B2B",hover_color="#212121",border_width=1,command=mini_player_setup)
configure_mini_player.pack(anchor="w",pady=(5,0))

if safe_settings_grab("miniplayer_startup"):
    miniplayer_startup_check.select()
    show_miniplayer_check.select()
else:
    mini_player.withdraw()

mini_player_drag_data = {"x": 0, "y": 0}

def start_mini_player_drag(event):
    mini_player_drag_data["x"] = event.x_root
    mini_player_drag_data["y"] = event.y_root

def drag_mini_player(event):
    dx = event.x_root - mini_player_drag_data["x"]
    dy = event.y_root - mini_player_drag_data["y"]

    x = mini_player.winfo_x() + dx
    y = mini_player.winfo_y() + dy

    mini_player.geometry(f"+{x}+{y}")

    mini_player_drag_data["x"] = event.x_root
    mini_player_drag_data["y"] = event.y_root

dragable_widgets = [mini_player_dragframe,mini_player_drag_instruct,mini_player_drag_miniplayer_preview]

for widget in dragable_widgets:
    widget.bind("<Enter>", lambda e:mini_player.configure(cursor="hand2"))
    widget.bind("<Leave>", lambda e:mini_player.configure(cursor="arrow"))

    widget.bind("<Button-1>", start_mini_player_drag)
    widget.bind("<B1-Motion>", drag_mini_player)



###---------------------------------------------------------------------------------
#LIBRARY SIDE MENU------------------------------------------------------------------

library_menu_frame = ctk.CTkFrame(root,fg_color="black",corner_radius=0,width=250)

library_menu_title = ctk.CTkLabel(library_menu_frame,text="Library",font=(GLOBAL_FONT,15,"bold"))
library_menu_title.place(x=5,y=4)

library_menu_info = ctk.CTkLabel(library_menu_frame,text="84 Songs ",font=(GLOBAL_FONT,15,"bold"),anchor="e")
library_menu_info.place(relwidth=1,y=4)
library_menu_title.lift()

def search_library_menu(event):
    query = library_menu_seartch.get()
    if query != "":        
        for widget in library_songs: 
            widget[0].pack_forget()

        for song_data in library_songs:
            if query.lower() in song_data[1].lower():
                song_data[0].pack(fill="x", pady=5)
        library_song_menu._parent_canvas.yview_moveto(0)
    else:
        for song_data in library_songs:
            song_data[0].pack(fill="x", pady=5)

library_menu_seartch = ctk.CTkEntry(library_menu_frame,width=237)
library_menu_seartch.place(x=5,y=30)
library_menu_seartch.bind("<KeyRelease>",search_library_menu)

library_song_menu = ctk.CTkScrollableFrame(library_menu_frame,corner_radius=0,fg_color="#000000")
library_song_menu.place(relwidth=1,relheight=0.8,y=60)

def append_library_song_to_current_dir():
    lw_append_song_to_cdir(current_song_hover)
    library_menu_button.lift()

add_song_to_library_button = ctk.CTkButton(library_song_menu,text="➕",fg_color="#000000",text_color="#ffffff",width=30,corner_radius=15,hover_color="#a2a1a1",bg_color="#252525",command=append_library_song_to_current_dir) #radius is half the diameter- to half the width is the corner radius :DDD
play_song_from_library_button = ctk.CTkButton(library_song_menu,text="▶️",fg_color="#000000",text_color="#ffffff",width=1,corner_radius=15,hover_color="#a2a1a1",bg_color="#252525",command=play_current_selected_library_song)
remove_song_from_library_button = ctk.CTkButton(library_song_menu,text="🗑️",fg_color="#000000",text_color="#ffffff",width=1,corner_radius=15,hover_color="#a2a1a1",bg_color="#252525",command=delete_from_library_menu) #radius is half the diameter- to half the width is the corner radius :DDD
###---------------------------------------------------------------------------------
###GENERAL FOCUS MENUS --------------------------------------------------------
def close_musicmenu():
    animate_close_menu(musicmenu,0.1,1,True)

bg_frame = ctk.CTkFrame(root,fg_color="black")
pywinstyles.set_opacity(bg_frame, value=0.8)

close = ctk.CTkButton(bg_frame,text="❌",fg_color="black",hover_color="grey",width=20,command=close_musicmenu)
close.place(relx=0.95,rely=0.01)

def add_bookmark():
    global bookmarks

    current_songname = CURRENT_TRACKDATA[2]
    song_has_bookmarkdata = find_bookmarks_from_songname(current_songname) # get from name
    if song_has_bookmarkdata != None: #if data is already written for it
        for i in range(len(bookmarks)):
            if bookmarks[i]["song"] == current_songname:
                bookmarks[i]["timestamps"].append(bookmark_track.get())
                bookmarks[i]["names"].append(bookmark_name_entry.get())

                safe_save_appdata(bookmarks_path, json.dumps(bookmarks))
                
    else:
        bookmarks.append({
            "song":current_songname,
            "timestamps":[bookmark_track.get()],
            "names":[bookmark_name_entry.get()]
            })
        print("created new entry")

    root.after(0,lambda: animate_close_menu(bookmark_menu,0,1,True)) #this function is only acsessed though the add button.     or atleast i hope, i dunno ill probs forget aboutit then itll turn into an issue later
    reload_bookmarks()
    reload_bookmarks_miniplayer()

###---------------------------------------------------------------------------------
###🔖BOOKMAKRS --------------------------------------------------------
bookmark_menu = ctk.CTkFrame(root,border_width=2,bg_color="#474747")

bookmark_title = ctk.CTkLabel(bookmark_menu,text="Bookmarks",font=(GLOBAL_FONT,28,"bold"))
bookmark_title.place(x=15,y=15)

bookmark_target = ctk.CTkLabel(bookmark_menu,text=f"'  -  {"if you're' seeing this, then i fricked something up"}'",font=(GLOBAL_FONT,13,"bold"))
bookmark_target.place(x=170,y=20)

track_instruction = ctk.CTkLabel(bookmark_menu,text="Adjust the track for the position of this bookmark",font=(GLOBAL_FONT,13,"bold"))
track_instruction.place(relx=0.02,rely=0.3)

bookmark_track_frame = ctk.CTkFrame(bookmark_menu,height=50)
bookmark_track_frame.place(relx=0.02,rely=0.4,relwidth=0.9)

bookmark_track = ctk.CTkSlider(bookmark_track_frame,command=update_preview_tracktime)
bookmark_track.place(relx=0,rely=0.4,relwidth=1)

bookmark_timestamp_preview = ctk.CTkLabel(bookmark_menu,text="345/345",font=(GLOBAL_FONT,13,"bold"),fg_color="#202020",corner_radius=5,width=90)
bookmark_timestamp_preview.place(relx=0.8,rely=0.3)

bookmark_name_instruction = ctk.CTkLabel(bookmark_menu,text="Name your bookmark",font=(GLOBAL_FONT,13,"bold"))
bookmark_name_instruction.place(relx=0.02,rely=0.57)

bookmark_name_entry = ctk.CTkEntry(bookmark_menu,border_width=2)
bookmark_name_entry.place(relx=0.02,rely=0.65,relwidth=0.9)
bookmark_name_entry.insert(ctk.END,"That good part")

add_bookmark_button = ctk.CTkButton(bookmark_menu,text="Add",border_width=2,fg_color="#2B2B2B",hover_color="#1a1a1a",command=add_bookmark)
add_bookmark_button.place(relx=0.72,rely=0.85)


close_bookmark_menu_butt = ctk.CTkButton(bookmark_menu,text="❌",fg_color="#2B2B2B",hover_color="grey",bg_color="#2B2B2B",width=20,command=close_bookmark_manager)
close_bookmark_menu_butt.place(relx=0.945,rely=0.01)
###---------------------------------------------------------------------------------
### ADD DATA MENU ----------------------------------------------------------
musicmenu = ctk.CTkFrame(root,border_width=2)
def add_music_menu():
    bg_frame.place(relwidth=1,relheight=1)
    
    musicmenu.place(relx=0.1,relwidth=0.8,
                rely=1,relheight=0.8)
    close.place(relx=0.95,rely=0.01)

    reset_menu_layers()
    animate_open_menu(musicmenu,-1,0.1,True)

volume_frame = ctk.CTkFrame(root,corner_radius=6,border_width=2,fg_color="#2B2B2B",background_corner_colors=("#474747","#000000","#474747","#474747"))
volume_frame.place(relx=-0.003,rely=0.571,relwidth=0.04,relheight=0.3)
pywinstyles.set_opacity(volume_frame,1,"#000000")


volume_slider = ctk.CTkSlider(volume_frame,orientation="vertical",command=set_volume_slider)
volume_slider.place(relx=0.2,rely=0.02,relheight=0.95)
volume_slider.set(safe_settings_grab("volume"))
set_volume_slider()

add_music_butt = ctk.CTkButton(bottom_options_bar,fg_color="#2B2B2B",hover_color="#1a1a1a",text="➕",width=25,command=add_music_menu)
add_music_butt.place(relx=0.037,rely=0.05)

library_menu_frame.lift()
# ADD MUSIC MENU THINGS:----------------------------------------------------------------
def profile_import_menu(menu_obj):
    from_yt_button.configure(fg_color="#2B2B2B")
    directory_menu_button.configure(fg_color="#2B2B2B")
    from_spotify_button.configure(fg_color="#2B2B2B")

    spotify_import_frame.place_forget()
    yt_import_frame.place_forget()
    create_directory_frame.place_forget()

    if menu_obj is yt_import_frame:
        yt_import_frame.place(relx=0,rely=0.12,relwidth=1,relheight=0.88)
        from_yt_button.configure(fg_color="#0A0A0A")
    if menu_obj is create_directory_frame:
        create_directory_frame.place(relx=0,rely=0.12,relwidth=1,relheight=0.88)
        directory_menu_button.configure(fg_color="#0A0A0A")
    if menu_obj is spotify_import_frame:
        spotify_import_frame.place(relx=0,rely=0.12,relwidth=1,relheight=0.88)
        from_spotify_button.configure(fg_color="#0A0A0A")

    reset_menu_layers()
######  YOUTUBE
    
from_yt_button = ctk.CTkButton(musicmenu,text="YouTube Download",border_width=1.5,fg_color="#2B2B2B",border_color="#666666",hover_color="#1a1a1a",font=(GLOBAL_FONT,16,"bold"),command=lambda:profile_import_menu(yt_import_frame))
from_yt_button.place(relx=0.02,rely=0.02)

yt_import_frame = ctk.CTkFrame(musicmenu,border_width=2,background_corner_colors=("#474747","#474747","black","black")) # im geniouse
yt_import_frame.place(relx=0,rely=0.12,relwidth=1,relheight=0.88)

yt_url_title = ctk.CTkLabel(yt_import_frame,text="YouTube URL",font=(GLOBAL_FONT,13,"normal"))
yt_url_title.place(relx=0.05,rely=0.05)

yt_url_entry = ctk.CTkEntry(yt_import_frame,border_width=1,placeholder_text="https://youtu.be/A-bCDEFG?si=HIJK",font=(GLOBAL_FONT,13,"normal"))
yt_url_entry.place(relx=0.05,rely=0.15,relwidth=0.88) 

import_status = ctk.CTkLabel(yt_import_frame,text="",text_color="red",wraplength=330,font=(GLOBAL_FONT,13,"normal"))
import_status.place(relx=0.2,rely=0.05)
import_status.lift()

yt_add_to_cdir = ctk.CTkCheckBox(yt_import_frame,text="Add to Current Playlist",font=(GLOBAL_FONT,13,"normal"))
yt_add_to_cdir.place(relx=0.05,rely=0.3)
yt_add_to_cdir.select()

yt_playlist_check = ctk.CTkCheckBox(yt_import_frame,text="Playlist",font=(GLOBAL_FONT,13,"normal"))
yt_playlist_check.place(relx=0.05,rely=0.4)

yt_import_console = ctk.CTkTextbox(yt_import_frame,fg_color="#101010",text_color="white",corner_radius=5,font=("cascadia code",13,"normal"))
yt_import_console.place(relx=0.05,rely=0.52,relwidth=0.88,relheight=0.3)
yt_import_console.configure(state="disabled")

def resolve_creator_str(creator):
    if type(creator) == str:
        return creator
    else:
        return ", ".join(creator)


def thread_download_yt(safe_url):
    import_youtube_button.configure(text="Downloading...",state="disabled")
    try:
        info = download_youtube(safe_url)
        entries = info.get("entries") #will return None if playlist, info.get() will work for regular songs.

        if entries: #if there are mutiple songs
            for entry in entries:
                songname = sanitize_filename(entry.get("title"))+".mp3"
                uploader = resolve_creator_str(entry.get("uploader"))

                lw_add_song(songname, yt_add_to_cdir.get(), uploader)

        else: #single song
            songname = sanitize_filename(info.get("title"))+".mp3"
            uploader = resolve_creator_str(info.get("uploader"))

            lw_add_song(songname,yt_add_to_cdir.get(), uploader)

        import_status.configure(text="Imported Successfully!",text_color="green")

    except yt_dlp.utils.DownloadError as e:
        import_status.configure(text=f"Could not download. - DownloadError",text_color="red")
    #except Exception as e:
        #import_status.configure(text=f"Unexpected Error - try again with console.",text_color="red")
        #print(f"--------------\nunexpected error while downloading or importing song: \n{e}\n------------")
    finally:
        import_youtube_button.configure(text="Import",state="normal")

    safe_save_appdata(directorys_path, json.dumps(song_directorys))

def import_youtube():
    sus_url = yt_url_entry.get()

    if sus_url.strip() == "":
        import_status.configure(text="URL is empty!",text_color="red")
        return
    if not("https://" in sus_url and "youtu" in sus_url):
        import_status.configure(text="Invalid URL!",text_color="red")
        return
    
    import_status.configure(text="Importing... This could take awhile.",text_color="white")
    root.update() # dosnt update till this ends. which is slowed by the download

    threading.Thread(target=thread_download_yt,args=(sus_url,)).start()
        
import_youtube_button = ctk.CTkButton(yt_import_frame,text="Import",width=80,height=26,border_width=1,fg_color="#2B2B2B",hover_color="#1a1a1a",command=import_youtube,font=(GLOBAL_FONT,14,"bold"))
import_youtube_button.place(relx=0.05,rely=0.85,relwidth=0.88)

def dir_exists(name):
    all_dirs = list(song_directorys.keys())
    return True if name in all_dirs else False
 
###### :ADD DIRECTORY
def create_dir():
    dir_status.configure(text="",text_color="white")

    target_name = dirname.get().strip()
    target_path = os.path.join(GLOBAL_MUSIC_DIR,target_name)


    if target_name == "":
        dir_status.configure(text="Cannot create directory with empty name.",text_color="red")
        return 

    if dir_exists(target_path):
        dir_status.configure(text="That directory already exists!",text_color="red")
        return 

    if "/" in target_name:
        dir_status.configure(text="Directorys cannot contain a path defining character. (' / ') ",text_color="red")
        return 

    song_directorys[os.path.join(GLOBAL_MUSIC_DIR,target_name)] = []
    song_directorys[GLOBAL_MUSIC_DIR].append(target_name)

    reload_current_directory_ui()
    close_focus_menus()

    """ #uh yeah no not right now...
    buildpath = GLOBAL_MUSIC_DIR
    subdirs = dirname.get().split("/")
    
    song_directorys[buildpath].append(subdirs[0])
    for i in range(len(subdirs)):
        cdirname = subdirs[i]
        buildpath = os.path.join(buildpath,cdirname)

        if dir_exists(buildpath):
            dir_status.configure(text="That directory already exists!",text_color="red")
            return
        if cdirname.get().strip() == "":
            dir_status.configure(text="Path build cancelled, path cannot be empty.",text_color="red")
            return 

        if i < len(subdirs)-1:
            song_directorys[buildpath] = []
            song_directorys[buildpath].append(subdirs[i+1])
    """
    

create_directory_frame = ctk.CTkFrame(musicmenu,border_width=2,background_corner_colors=("#474747","#474747","black","black"))

dirtitle = ctk.CTkLabel(create_directory_frame,text="Enter Directory Name:",font=(GLOBAL_FONT,28,"bold"))
dirtitle.place(relx=0.05,rely=0.1)

dirname = ctk.CTkEntry(create_directory_frame,placeholder_text="Type directory name here",font=(GLOBAL_FONT,22,"bold"))
dirname.place(relx=0.05,rely=0.25,relwidth=0.8)

dir_status = ctk.CTkLabel(create_directory_frame,text="",text_color="red",font=(GLOBAL_FONT,14,"bold"))
dir_status.place(relx=0.02,rely=0.85)

import_dir_button = ctk.CTkButton(create_directory_frame,text="Add Directory",border_width=2,fg_color="#2B2B2B",hover_color="#1a1a1a",command=create_dir)
import_dir_button.place(relx=0.72,rely=0.85)

directory_menu_button = ctk.CTkButton(musicmenu,text="Create Directory",border_width=2,border_color="#666666",fg_color="#2B2B2B",hover_color="#1a1a1a",font=(GLOBAL_FONT,16,"bold"),command=lambda:profile_import_menu(create_directory_frame))
directory_menu_button.place(relx=0.68,rely=0.02)

###### SPOTIFY:
from_spotify_button = ctk.CTkButton(musicmenu,text="Spotify Download",border_width=1.5,fg_color="#2B2B2B",border_color="#666666",hover_color="#1a1a1a",font=(GLOBAL_FONT,16,"bold"),command=lambda:profile_import_menu(spotify_import_frame))
from_spotify_button.place(relx=0.35,rely=0.02)

spotify_import_frame = ctk.CTkFrame(musicmenu,border_width=2,background_corner_colors=("#474747","#474747","black","black")) # ok im back to nameing things normally cuz i realize that bad names are bad for 1000 lines of code..
spotify_import_frame.place(relx=0,rely=0.12,relwidth=1,relheight=0.88)

spotify_url_title = ctk.CTkLabel(spotify_import_frame,text="Spotify Album/Playlist/Track URL",font=(GLOBAL_FONT,13,"normal"))
spotify_url_title.place(relx=0.05,rely=0.05)

spotify_url_entry = ctk.CTkEntry(spotify_import_frame,border_width=1,placeholder_text="https://open.spotify.com/playlist/1RO5K4woAzDsGGugGgwd8X")
spotify_url_entry.place(relx=0.05,rely=0.15,relwidth=0.55) 

spotify_import_status = ctk.CTkLabel(spotify_import_frame,text="",text_color="red",wraplength=330,font=(GLOBAL_FONT,13,"normal"))
spotify_import_status.place(relx=0.2,rely=0.05)
spotify_import_status.lift()

spotify_location_title = ctk.CTkLabel(spotify_import_frame,text="Download Location:",font=(GLOBAL_FONT,13,"normal"))
spotify_location_title.place(relx=0.05,rely=0.3)

spotify_location_entry = ctk.CTkEntry(spotify_import_frame,border_width=1,font=(GLOBAL_FONT,13,"normal"))
spotify_location_entry.place(relx=0.05,rely=0.4,relwidth=0.55)
spotify_location_entry.insert(ctk.END,f"/{music_path}")
spotify_location_entry.configure(state="disabled")

spotify_add_to_cdir_check = ctk.CTkCheckBox(spotify_import_frame,text="Add to current playlist",font=(GLOBAL_FONT,13,"normal"))
spotify_add_to_cdir_check.place(relx=0.05,rely=0.54)

spotify_output_dir_button = ctk.CTkButton(spotify_location_entry,text="📂",width=15,border_width=1,border_color="#565B5E",fg_color="#343638",hover_color="#1a1a1a",bg_color="#565B5E",command=open_appdata_song_dir)
spotify_output_dir_button.place(relx=0.92,rely=0)

spotify_import_console = ctk.CTkScrollableFrame(spotify_import_frame,fg_color="#101010",corner_radius=5)
spotify_import_console.place(relx=0.65,rely=0.05,relwidth=0.32,relheight=0.71)


#spotify_dlp_creds_button = ctk.CTkButton(spotify_import_frame,text="API Keys",width=80,height=26,border_width=1,fg_color="#2B2B2B",hover_color="#1a1a1a",font=("Inter",14,"bold"))

#made a whole damn menu just to discover that this shi dont work with spotify....
#it was good looking too...

#spotify_dlp_creds_button.place(relx=0.05,rely=0.85,relwidth=0.3) #spotify-dlp can suck my di-     megpoids.  uh.. yeah..

def download_track_from_search(title, artist, output_dir, ffmpeg_path):
    print(f"downloadin {title}")

    # same sanitizing yt-dlp uses (turns "/" into the lookalike ⧸, etc.)
    safe_name = sanitize_filename(title)
    base_path = os.path.join(output_dir, safe_name)
    final_path = base_path + ".mp3"

    # '%' has special meaning in outtmpl, so escape it
    outtmpl = base_path.replace("%", "%%") + ".%(ext)s"

    ydl_opts = {
        "format": "bestaudio/best",
        "postprocessors": [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3"},
            {"key": "FFmpegThumbnailsConvertor", "format": "jpg"},
            {"key": "EmbedThumbnail"},
            {"key": "FFmpegMetadata"},
        ],
        "writethumbnail": True,
        "ffmpeg_location": ffmpeg_path,
        "outtmpl": outtmpl,
        "js_runtimes": {"deno": {"path": deno_path}},
        "remote_components": ["ejs:github"],
        "noplaylist": True,
    }

    # clean up weird whitespace like \xa0
    artist = " ".join(artist.split())          # cleans \xa0 etc.
    first_artist = artist.split(",")[0].strip() 

    queries = [
        f"ytsearch1:{artist} - {title} audio",
        f"ytsearch1:{title} - {artist}audio",
        f"ytsearch1:{first_artist} - {title}",
        f"ytsearch1:{first_artist} {title} official",
        f"ytsearch1:{title} {first_artist}",
    ]

    info = None
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        for q in queries:
            result = ydl.extract_info(q, download=False)   # just check first
            if result.get("entries"):
                info = ydl.extract_info(q, download=True)  # found one, download it
                break

    if info is None:
        raise RuntimeError(f"No search results for '{artist} - {title}'")

    if not os.path.exists(final_path):
        raise FileNotFoundError(f"Expected file not found: {final_path}")

    try:
        tags = EasyID3(final_path)
        tags["title"] = title
        tags["artist"] = artist
        tags.save()
    except:
        print("failed to write data to song")

    return info["entries"][0], final_path

spotify_import_labels = []
def reload_spotify_import_statuses(songs):
    for widget in spotify_import_labels:
        widget.destroy()
    spotify_import_labels.clear()

    for data in songs:
        label = ctk.CTkLabel(spotify_import_console,text=" "+data["title"],fg_color="#222222",anchor="w",width=360)
        label.pack(padx=5,pady=5,fill=ctk.X,expand=True,anchor="n")

        spotify_import_labels.append(label)

def validate_spotify_url(url:str)->bool:
    if "spotify.com" in url and "https://" in url and url != "":
        return True
    else:
        return False

is_downloading = False
def toggle_spotify_download():
    global is_downloading

    sus_url = spotify_url_entry.get().strip()
    
    if sus_url == "":
        spotify_download_status.configure(text=f"Empty URL.",text_color="red")
        return 

    #Incomplete URL substring sanitization
    #The string spotify.com may be at an arbitrary position in the sanitized URL.

    #dunno what that means but ok heres better sanatization or something
    if not validate_spotify_url(sus_url): 
        spotify_download_status.configure(text=f"Invalid URL",text_color="red")
        return
    is_downloading = False

    if not is_downloading:
        is_downloading = True
        threading.Thread(target=import_spotify_playlist).start()
    else:
        is_downloading = False
        spotify_import_youtube_button.configure(state="disabled",text="Canceling...")

def import_spotify_playlist():
    global is_downloading

    spotify_import_youtube_button.configure(text="Cancel Download")
    playlist_contents = get_spotify_playlist_tracks(spotify_url_entry.get())
    if playlist_contents:

        reload_spotify_import_statuses(playlist_contents)
        for i in range(len(playlist_contents)):
            if is_downloading == True:
                current_song = playlist_contents[i]
                spotify_import_labels[i].configure(fg_color="#DEDEDE",text_color="#000000")

                spotify_download_progress.set((i+1)/len(playlist_contents))
                spotify_download_status.configure(text=f"({i+1} / {len(playlist_contents)}) Downloading - '{current_song['title']}'",text_color="white")
                root.update()
                try:
                    if not current_song["title"]+".mp3" in all_library_songs: #ok so you can have 2 diff files w/ the same name but diff type and i guess thats okay
                        _, final_path = download_track_from_search(current_song["title"],current_song["artist"],music_path,ffmpeg_path) #heh.. i havent  heard  that name in   yeearrs son.  let me  tell  you a  bout a good ol   friend of mine,   gdir... - hey, are you okay? who tf are you talking about gdir isn't even here...
                        lw_add_song(os.path.basename(final_path), spotify_add_to_cdir_check.get(), current_song["artist"]) 
                        
                        spotify_download_status.configure(text="Song Imported Successfully!",text_color="green")
                        spotify_import_labels[i].configure(fg_color="#A2FF97",text_color="#000000")
                    else:
                        spotify_download_status.configure(text="Song Imported Successfully!",text_color="green")
                        spotify_import_labels[i].configure(fg_color="#FCED77",text_color="#000000",text=f" {current_song["title"]} - Already Imported")
                    root.update()
                except Exception as e:
                    spotify_import_labels[i].configure(fg_color="#FF6557",text=f" {current_song["title"]} - Failed")
                    spotify_download_status.configure(text=f"({i+1} / {len(playlist_contents)}) Failed - '{current_song['title']}'",text_color="white")
                    root.update()
                    print(f"spotify import error:\n {e}")
                spotify_import_frame.lift()
            else:
                spotify_import_youtube_button.configure(state="normal",text="Import")
                is_downloading = False
                spotify_download_status.configure(text=f"Import Canceled.",text_color="yellow")
                return
        spotify_download_status.configure(text=f"Playlist Imported!",text_color="green")
    else:
        spotify_download_status.configure(text="ERROR: Could not reach playing. Please make sure that you have a VALID, PUBLIC, url. The url CANNOT reference a albumb or single track.",text_color="red")

    spotify_import_youtube_button.configure(state="normal",text="Import")
    reload_all_lib_songs()
    spotify_import_frame.lift()
    is_downloading = False

    safe_save_appdata(directorys_path,json.dumps(song_directorys))
    reset_menu_layers()

spotify_import_youtube_button = ctk.CTkButton(spotify_import_frame,text="Import",width=80,height=26,border_width=1,fg_color="#2B2B2B",hover_color="#1a1a1a",command=toggle_spotify_download,font=(GLOBAL_FONT,14,"bold"))
spotify_import_youtube_button.place(relx=0.05,rely=0.65,relwidth=0.55)


#SPOTIFY API
def get_spotify_playlist_tracks(playlist_url):
    try:
        playlist_id = playlist_url.split("/playlist/")[1].split("?")[0]
        embed_url = f"https://open.spotify.com/embed/playlist/{playlist_id}"

        resp = requests.get(embed_url, headers={"User-Agent": "Mozilla/5.0"},timeout=5)
        match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.+?)</script>', resp.text) #why's it red?    in vs? huh
        data = json.loads(match.group(1))

        entity = data["props"]["pageProps"]["state"]["data"]["entity"]
        tracks = []
        for item in entity["trackList"]:
            tracks.append({
                "title": item["title"],
                "artist": item["subtitle"],  # usually "Artist1, Artist2"
            })
        return tracks
    except Exception as e:
        return None

spotify_download_status = ctk.CTkLabel(spotify_import_frame,text="Download Status",font=(GLOBAL_FONT,13,"normal"))
spotify_download_status.place(relx=0.05,rely=0.77)

spotify_download_progress = ctk.CTkProgressBar(spotify_import_frame,corner_radius=20,progress_color="#248DDE")#DIHHHHHH
spotify_download_progress.place(relx=0.05,rely=0.87,relwidth=0.88)
spotify_download_progress.set(0)

def apply_playoffset_tween(time=0):
    global playing_xoffset
    if time < 80:
        playing_xoffset = round(cubic_bounce(0,-80,time/80))
        time += 1
        root.after(5,lambda:apply_playoffset_tween(time))

def find_bookmarks_from_songname(name):
    for bookmark in bookmarks:
        if bookmark["song"] == name:
            return bookmark
    return None

def seek_to_bookmark(index):
    selected_bookmark = find_bookmark_index_from_name(CURRENT_TRACKDATA[2])
    timestamp = bookmarks[selected_bookmark]["timestamps"][index]
    timeline_slider.set(timestamp)
    
    hold_pausestate = pause_state.get()

    seek_pos(None)

    if not hold_pausestate:#if not paused
        manage_pause(False) # then play, seek_pos() pauses it by default, so we wanna preserve that state

timestamp_hover_frame = ctk.CTkFrame(root,border_width=15,fg_color="black",border_color="white")  #no clue why you cant see it but worth a shot i guess
timestamp_hover_name = ctk.CTkLabel(timestamp_hover_frame,text="",fg_color="transparent")
timestamp_hover_name.pack()

miniplayer_timestamp_frame = ctk.CTkFrame(mini_player,border_width=15,fg_color="black",border_color="white")  #no clue why you cant see it but worth a shot i guess
miniplayer_timestamp_name = ctk.CTkLabel(miniplayer_timestamp_frame,text="",fg_color="transparent")
miniplayer_timestamp_name.pack()

def timestamp_hover(event,index,location_y=350):
    timestamp_widget = bookmark_frames[index]
    location_x = timestamp_widget.winfo_x()

    timestamp_hover_name.configure(text=f"  {bookmarks[find_bookmark_index_from_name(CURRENT_TRACKDATA[2])]['names'][index]}  ") #sonion... what the fu
    
    timestamp_hover_frame.place(x=location_x,y=location_y) #yeah y pos kinda broke but it dosnt really matter
    timestamp_hover_frame.lift()

def hover_timestamp_leave(event):
    timestamp_hover_frame.place_forget()

def hover_timestamp_miniplayer(event,index,location_y=5):
    timestamp_widget = bookmark_frames[index]
    location_x = timestamp_widget.winfo_x()

    miniplayer_timestamp_name.configure(text=f"  {bookmarks[find_bookmark_index_from_name(CURRENT_TRACKDATA[2])]['names'][index]}  ") #sonion... what the fu
    
    miniplayer_timestamp_frame.place(x=location_x,y=location_y) #yeah y pos kinda broke but it dosnt really matter
    miniplayer_timestamp_frame.lift()

def leave_timestamp_miniplayer(event):
    miniplayer_timestamp_frame.place_forget()

def reload_bookmarks():
    #4. bookmarks (oohhhhh scarryyyyy)
    for bookmark in bookmark_frames:
        bookmark.destroy()
    bookmark_frames.clear()  #.clear() is a mutation, no need for global declaration


    bookmark_data = find_bookmarks_from_songname(CURRENT_TRACKDATA[2])
    if bookmark_data: #if any data exists for this song
        timestamps = bookmark_data["timestamps"]

        for i in range(len(timestamps)):
            indicator = ctk.CTkButton(timeline_slider,width=6,height=15,fg_color="white",corner_radius=5,text="",command=lambda index=i:seek_to_bookmark(index),bg_color="#2B2B2B")
            indicator.place(relx=timestamps[i]) # timestamp is recorded in the slider (0-1) on the manager, and so is relx (0-1), so this becomes really easy

            indicator.bind("<Enter>",lambda event,index=i:timestamp_hover(event,index))
            indicator.bind("<Leave>",hover_timestamp_leave)
            bookmark_frames.append(indicator) # so they can be removed later

miniplayer_bookmark_frames = []
def reload_bookmarks_miniplayer():
    for bookmark in miniplayer_bookmark_frames:
        bookmark.destroy()
    miniplayer_bookmark_frames.clear()  #.clear() is a mutation, no need for global declaration


    bookmark_data = find_bookmarks_from_songname(CURRENT_TRACKDATA[2])
    if bookmark_data: #if any data exists for this song
        timestamps = bookmark_data["timestamps"]

        for i in range(len(timestamps)):
            indicator = ctk.CTkButton(miniplayer_interface.timeline_slider,width=6,height=15,fg_color="white",corner_radius=5,text="",command=lambda index=i:seek_to_bookmark(index),bg_color="#2B2B2B")
            indicator.place(relx=timestamps[i]) # timestamp is recorded in the slider (0-1) on the manager, and so is relx (0-1), so this becomes really easy

            indicator.bind("<Enter>",lambda event,index=i:hover_timestamp_miniplayer(event,index))
            indicator.bind("<Leave>",leave_timestamp_miniplayer)
            miniplayer_bookmark_frames.append(indicator) # so they can be removed later

def start_subtitles(songname):
    path = os.path.join(music_path, songname+".vtt")
    if os.path.exists(path):
        status = current_subtitle.import_captions(path)
        
        return status
    else:
        return False

def select_song(customindex=FOCUS_INDEX, songdir=None, replay_prevention=False):
    global CURRENT_TRACKDATA
    global current_music_lenght
    global seek_offset
    global playback_counted

    playback_counted = False

    if songdir == None:
        image, song_dir, name, uploader = safeload_song(all_songs[customindex][2], get_artist=True)
    else:
        image, song_dir, name, uploader = safeload_song(songdir,usedir=True, get_artist=True)

    if song_dir:
        if os.path.exists(song_dir): 
            head, tail = os.path.splitext(name)
            song_name = os.path.basename(name)

            print(f"request to play song {name}")

            if CURRENT_TRACKDATA and replay_prevention:
                if CURRENT_TRACKDATA[2] == song_name:
                    return
                
            CURRENT_TRACKDATA = (image,song_dir,song_name)
            
            mixer.music.load(song_dir)
            
            if tail == ".mp3":
                current_music_lenght = MP3(song_dir).info.length * 1000 # seconds -> ms
            elif tail == ".wav":
                current_music_lenght = WAVE(song_dir).info.length * 1000 # seconds -> ms
            elif tail == ".ogg":
                current_music_lenght = OggVorbis(song_dir).info.length * 1000

            seek_offset = 0
            timeline_slider.set(0)
            miniplayer_interface.timeline_slider.set(0)
            manage_pause(customstate=False) # starts playback from seek_offset (0) and sets play_start_time

            reload_bookmarks() # conveient lil guy, aint he?
            reload_bookmarks_miniplayer() #and his friend :D .. or enemy... i dunno
            #title update-----------------------------------------------
            current_song_name = sanatize_UI_songname(song_name)
            song_title_text.configure(text=current_song_name)
            song_creator_text.configure(text=uploader)

            #subtitles-----------------------------------------------
            current_subtitle.remove_captions() #unconditionally
            if load_subtitles_check.get():
                captions_status = start_subtitles(song_name)
                if captions_status:
                    current_subtitle.FOCUS_INDEX = 1
            else:
                captions_status = None

            #discord-----------------------------------------------
            all_gdirnames = GLOBAL_MUSIC_DIR.replace('\\',"/").split("/")
            gdirlen = len(all_gdirnames)

            short_gdirname = f"{all_gdirnames[gdirlen-1]}"

            rp_creator = truncate_string(uploader,25)
            rp_name = truncate_string(current_song_name,25)

            threading.Thread(target=update_presence,args=(rp_creator,rp_name)).start()
            root.update_idletasks()
            #BG image-----------------------------------------------
            if image:
                width, height = image.size

                scale = max(root_w / width, root_h / height)

                new_width = int(width * scale)
                new_height = int(height * scale)

                bg_image = image.resize((new_width//round(bg_blur_slider.get()*100), new_height//round(bg_blur_slider.get()*100)), Image.Resampling.LANCZOS)

                bg_image = bg_image.resize((new_width, new_height), Image.Resampling.LANCZOS)
                if captions_status:
                    bg_image = blur_sideimage(bg_image)

                bgimage = ctk.CTkImage(bg_image, size=(new_width, new_height))
                bglabel.configure(image=bgimage,text="")
            else:
                bgimage = ctk.CTkImage(Image.new("RGB",(root_w,root_h),"#000000"), size=(root_w, root_h))
                bglabel.configure(image=bgimage)

            #add to recents
            if song_name in recent_songs:
                recent_songs.remove(song_name)

            recent_songs.insert(0,song_name)
            #removed song lenght limit because if you play enough songs in one album, it just forgets about it. however, the recents list can only go up to how many songs you have, and no more
            
            miniplayer_interface.subtitle_renderer.remove_captions() #both, unconditionally
            miniplayer_interface.update_song(current_song_name, uploader, round_image(crop_square_image(image,30),8))
            if show_miniplayer_check.get():
                path = os.path.join(music_path, song_name+".vtt")
                if os.path.exists(path):
                    miniplayer_interface.subtitle_renderer.import_captions(path)
                    miniplayer_interface.subtitle_info.pack_forget()
                else:
                    miniplayer_interface.subtitle_info.pack(fill=ctk.BOTH)
            
            
        
        else:
            bgimage = ctk.CTkImage(Image.new("RGB",(root_w,root_h),"#000000"), size=(root_w, root_h))
            bglabel.configure(image=bgimage,text="Huh...\nIt looks like the song you are trying to \nplay has a mis-matched filename with the library...\n\nPlease dont change filenames in the file exporer,\n and leave data handeling to the app. \n\nFor now, you can clean up unknown \nsongs in the settings menu.")

    apply_playoffset_tween() #animate the bounce :D
    reset_menu_layers()

def clear_songframes():
    for i in range(len(all_songs)):
        song = list(all_songs[i])

        if isinstance(song[0], Image.Image):
            song[0].close()

        song[0] = None
        all_songs[i] = tuple(song)

    for i in range(len(song_frames)):
        if len(song_frames[i]) == 3:
            image_label = song_frames[i][1]
            
            if image_label.cget("image"):
                del image_label._image # found you. 
                image_label.ctkimage = None

        song_frames[i][0].destroy() 
    song_frames.clear()

    gc.collect()


def reload_recents_directory_ui(): #VERY DIFFERENT- USED ONLY FOR RECENT
    clear_songframes()    #destroy UI
    #compile_music_cache() #songs are compiled differnetly for recents.
    create_recents_songframes()   #create new UI - but for the home menu lol

def reload_current_directory_ui(): #very convient :D  normally global_music_dir is just changed globally externally so we can do whatever we want before hand and it adaps.. like... mahoraga..... yeh... im calling it that now
    global PLAYING_INDEX
    PLAYING_INDEX = None
    songframe_option_button.place_forget()
    
    clear_songframes()    #destroy UI
    compile_music_cache() #recompile songs list
    create_songframes()   #create new UI

def bind_songframe_button_thing(selection_index):
    global FOCUS_INDEX
    global PLAYING_INDEX
    global GLOBAL_MUSIC_DIR
    global RENDER_INDEX
    
    if selection_index == "back":
        FOCUS_INDEX = selection_index
        PLAYING_INDEX = None
        FOCUS_INDEX = 0
        GLOBAL_MUSIC_DIR = os.path.dirname(GLOBAL_MUSIC_DIR)# back one
        
        reload_current_directory_ui()
    else:
        _, _, name, _ = all_songs[selection_index]
        if selection_index != PLAYING_INDEX:
            song_type = valid_audio_name(name)
            if song_type == "dir":
                future_dir = os.path.join(GLOBAL_MUSIC_DIR,name)

                if not future_dir in song_directorys:
                    song_directorys[future_dir] = []
                
                GLOBAL_MUSIC_DIR = future_dir
                FOCUS_INDEX = selection_index
                PLAYING_INDEX = None
                RENDER_INDEX = -100
                RENDER_INDEX = 5
                FOCUS_INDEX = 0
                
                reload_current_directory_ui()
            elif song_type == "song":
                FOCUS_INDEX = selection_index
                PLAYING_INDEX = selection_index

                select_song(selection_index, replay_prevention=True)

def bind_select_cursor(event=None):
    root.configure(cursor="hand2")

def remove_song_from_cdir():
    song_options_frame.place_forget()
    try:
        target_song = list(all_songs[songframe_option_index])
        songname = target_song[2]

        audio_status = valid_audio_name(target_song[2])
        if audio_status == "dir": #remove full directory
                target_directory = os.path.join(GLOBAL_MUSIC_DIR,songname)

                song_directorys.pop(target_directory) #remove folder
                song_directorys[GLOBAL_MUSIC_DIR].pop(song_directorys[GLOBAL_MUSIC_DIR].index(songname)) #remove link

                all_directorys = list(song_directorys.keys())
                for cdir in all_directorys:
                    if target_directory in cdir and target_directory != cdir: #if this cdir is a child of the target folder
                        song_directorys.pop(cdir) #remove the child folder
        elif audio_status == "song":
            song_index = song_directorys[GLOBAL_MUSIC_DIR].index(songname) #2: name
            song_directorys[GLOBAL_MUSIC_DIR].pop(song_index)

            del target_song[0] #0: image, fully removed from memory
            all_songs.pop(songframe_option_index)

            recent_songs.remove(songname)

    except Exception as e:
        print(f"failed to remove song: {e}") #just in case man, you can never be too careful...

    reload_current_directory_ui()

    songframe_option_button.place_forget()
    rebind_all_songframes()

def rename_song_from_entry(): #nope it wasent apparently good enough.. NOW IT IS THOUGH
    global song_directorys, all_library_songs, bookmarks, library_data
    original_name = all_songs[songframe_option_index][2]

    original_status = valid_audio_name(original_name)
    if original_status == "song":
        newname = new_name_entry.get()+os.path.splitext(original_name)[1]
    elif original_status == "dir":
        newname = new_name_entry.get()
    
    song_options_frame.place_forget()

    rename_status.configure(text="")

    print(f"ORIGINAL NAME: {original_name}")
    print(f"NEW NAME: {newname}")

    should_restart_song = False
    if CURRENT_TRACKDATA: #if a song is loaded
        if CURRENT_TRACKDATA[2] == original_name: #if OUR song is loaded
            manage_pause(customstate=True)
            mixer.music.unload()
            should_restart_song = True


    if original_status == "song":
        if os.path.exists(os.path.join(music_path,original_name)): #check for OLD file
            if newname.strip() == "":
                rename_status.configure(text="Cannot have empty name!")
                return

            if "/" in newname:
                rename_status.configure(text="Cannot contain directory determining characters")
                return

            if os.path.exists(os.path.join(music_path,newname)): #check if NEW name is already taken
                rename_status.configure(text="Name already exists.")
                return

            try:
                os.rename(os.path.join(music_path,original_name),os.path.join(music_path,newname))
            except Exception as e:
                rename_status.configure(text=f"OS Error: {e}")
                print(f"rename cancelled due to os error. (invalid, already taken, ect...)\n{e}")
                return

            subtitle_path = os.path.join(music_path,original_name)+".vtt"
            if os.path.exists(subtitle_path):
                try:
                    os.rename(subtitle_path,os.path.join(music_path,newname)+".vtt")
                except Exception as e:
                    rename_status.configure(text=f"OS Error: {e}")
                    print(f"rename (subtitle) cancelled due to os error. \n{e}")
                    return
                
            apply_rename_btn.configure(state="disabled")
            all_directorys = list(song_directorys.keys())

            for cdir in all_directorys: #change all references in song_directorys
                for i in range(len(song_directorys[cdir])):
                    current_songname = song_directorys[cdir][i]
                    if current_songname == original_name:
                        song_directorys[cdir][i] = newname

            for bookmark in bookmarks:
                if bookmark["song"] == original_name:
                    bookmark["song"] = newname #huh, that was... really easy, actually..

            if original_name in recent_songs:
                recent_index = recent_songs.index(original_name)
                recent_songs[recent_index] = newname

            for data in library_data:
                if data["name"] == original_name:
                    data["name"] = newname

            all_library_songs[all_library_songs.index(original_name)] = newname

            load_song_library()
        else:
            print("rename failed due to nonexistsant file. song direcotry will be reserved though.")

        if should_restart_song:
            restart_current_song() #i mean i could save where we were but uh... nah
    elif original_status == "dir":
        if newname.strip() == "":
            rename_status.configure(text="Cannot have empty name!")
            return

        if "/" in newname:
            rename_status.configure(text="Cannot contain directory determining characters")
            return

        if "." in newname:
            rename_status.configure(text="Cannot contain file extention determining characters.")
            return

        if dir_exists(newname):
            rename_status.configure(text="Directory already exists!")
            return

        apply_rename_btn.configure(state="disabled")

        all_directorys = list(song_directorys.keys())
        for i in range(len(all_directorys)):
            cdir = all_directorys[i]
            testname = os.path.basename(cdir)

            if testname == original_name:
                contentsave = song_directorys[cdir]

                song_directorys.pop(cdir)                                             #remove the folder
                song_directorys[os.path.join(GLOBAL_MUSIC_DIR,newname)] = contentsave #make a new one with same contents

                song_directorys[GLOBAL_MUSIC_DIR][song_directorys[GLOBAL_MUSIC_DIR].index(original_name)] = newname #rename the link


        #update the child folders to link to that same dir
        orig_full = os.path.join(GLOBAL_MUSIC_DIR,original_name)
        for i in range(len(all_directorys)):
            cdir = all_directorys[i]
            if orig_full in cdir and orig_full != cdir: #if this cdir is a child of the target folder
                contentsave = song_directorys[cdir] #save what was in it

                song_directorys.pop(cdir)                                             #remove the folder
                song_directorys[cdir.replace(original_name,newname)] = contentsave #make a new one with same contents, but new dir

    apply_rename_btn.configure(state="normal")

    song_directorys[GLOBAL_MUSIC_DIR].sort() #sort
    reload_current_directory_ui() #reload the UI with the new data.
    close_rename_menu()

def close_rename_menu():
    song_options_frame.place_forget()
    animate_close_menu(rename_frame,0.2,1,True)
    close.place(relx=0.95,rely=0.01)

rename_frame = ctk.CTkFrame(root,width=500,height=240,border_width=1,border_color="#666666")
rename_frame.place(relx=0.15,rely=-1)

rename_title = ctk.CTkLabel(rename_frame,text="Rename Song",font=(GLOBAL_FONT,19,"bold")) #why dose this spelling look so wrong?
rename_title.place(x=5,y=5)

rename_title_separator = ctk.CTkFrame(rename_frame,height=2,fg_color="#666666")
rename_title_separator.place(relx=0.05,relwidth=0.9,y=40)

old_name_rename = ctk.CTkLabel(rename_frame,text="Old Name:",font=(GLOBAL_FONT,15,"normal")) 
old_name_rename.place(x=5,y=45)

old_name_entry = ctk.CTkEntry(rename_frame,font=(GLOBAL_FONT,14,"normal"),width=480,height=26) 
old_name_entry.place(x=5,y=70)

new_name_rename = ctk.CTkLabel(rename_frame,text="New Name:",font=(GLOBAL_FONT,15,"normal")) 
new_name_rename.place(x=5,y=110)

new_name_entry = ctk.CTkEntry(rename_frame,font=(GLOBAL_FONT,14,"normal"),width=480,height=26)
new_name_entry.place(x=5,y=140)

rename_status = ctk.CTkLabel(rename_frame,text="",font=(GLOBAL_FONT,15,"bold"),height=20,text_color="red")
rename_status.place(x=150,y=10)

cancel_rename_btn = ctk.CTkButton(rename_frame,text="Cancel",border_width=1,border_color="#666666",height=26,fg_color="#333333",hover_color="#320000",command=close_rename_menu)# ive really been likeing this style but i gotta add themes soon so hopefully the idea sticks...
apply_rename_btn = ctk.CTkButton(rename_frame,text="Rename",border_width=1,border_color="#666666",height=26,fg_color="#333333",hover_color="#111111",command=rename_song_from_entry)

cancel_rename_btn.place(relx=0.02,relwidth=0.95,rely=0.74)
apply_rename_btn.place(relx=0.02,relwidth=0.95,rely=0.87)


#delete menu:
delete_frame = ctk.CTkFrame(root,width=400,height=280,border_width=1,border_color="#666666")
delete_frame.place(relx=0.2,rely=-1)

delete_title = ctk.CTkLabel(delete_frame,text="Delete Song",font=(GLOBAL_FONT,18,"bold"))
delete_title.place(x=5,y=5)

delete_song_title = ctk.CTkLabel(delete_frame,text="song name askdjhksdlf ansdlfkj",font=(GLOBAL_FONT,15,"bold"),fg_color="#181818",corner_radius=5) 
delete_song_title.place(relx=0.05,relwidth=0.90,y=45)

delete_song_info = ctk.CTkLabel(delete_frame,text="By deleting a song, you are fully \nremoving it from the library, as well\n as all instances of it in your playlists.\n\n This action is not recoverable unless \nyou download this song again.\n\n\n Are you sure you want to continue?",font=(GLOBAL_FONT,13,"normal")) 
delete_song_info.place(relx=0.05,relwidth=0.90,y=83)

cancel_delete_btn = ctk.CTkButton(delete_frame,text="Cancel",border_width=1,border_color="#666666",height=20,fg_color="#333333",hover_color="#111111",command=close_delete_menu)
delete_song_btn = ctk.CTkButton(delete_frame,text="Delete",border_width=1,border_color="#666666",height=20,fg_color="#721212",hover_color="#DE2929") #command is assigned when we know what song we are targeting

cancel_delete_btn.place(rely=0.88,relx=0.02)
delete_song_btn.place(rely=0.88,relx=0.62)

def strip_songframe_image(img, STRIP_W=300, STRIP_H=40):
    w, h = img.size
    left = max(0, (w - STRIP_W) // 2)
    top = max(0, (h - STRIP_H) // 2)
    return img.crop((left, top, left + STRIP_W, top + STRIP_H)).convert("RGB")

def open_rename_menu():
    sanatized_name = sanatize_UI_songname(all_songs[songframe_option_index][2])

    old_name_entry.configure(state="normal")
    old_name_entry.delete(0,ctk.END)
    old_name_entry.insert(0,sanatized_name)
    old_name_entry.configure(state="disabled")

    new_name_entry.delete(0,ctk.END)
    new_name_entry.insert(0,sanatized_name)

    bg_frame.place(relwidth=1,relheight=1)
    close.place_forget() #so uh we kinda gotta hide just for this menu cuz its for something else but like why did i call it this? im not gonna change it but this seriously didnt like interfere with anything?

    reset_menu_layers()
    
    animate_open_menu(rename_frame,-1,0.2,True)

def download_subitles_thread(url,filename):
    sub_languages = sub.download_vtt_subtitles(url) #url

    subtitles.import_status.pack_forget()
    subtitles.import_progress.pack_forget()

    if type(sub_languages) != list:    
        subtitles.import_status.configure(text=f"Couldn't download subtitles.\n\nThis song may not have custom captions, or an error occurred while retrieving them.\n\nAutomatic captions aren't allowed.\n\n({sub_languages})",height=500,width=500)
        subtitles.import_status.pack(pady=50)
        sub.center_rel_widget(subtitles.import_frame,0.7,0.7)
    else:   
        subtitles.create_lang_options(sub_languages, filename)

def close_subtitle_menu():
    animate_close_menu(subtitles.import_frame,0.15,1,True)
    close_subtitle_downloader_button.pack_forget()

close_subtitle_downloader_button = ctk.CTkButton(bg_frame,text="❌",fg_color="black",hover_color="grey",width=20,command=close_subtitle_menu)

def start_download_subtitle_menu():
    sub.center_rel_widget(subtitles.import_frame,0.3,0.7)
    subtitles.set_UI(subtitles.IMPORTING)

    close_subtitle_downloader_button.place(relx=0.95,rely=0.01)
    bg_frame.place(relwidth=1,relheight=1)

    animate_open_menu(subtitles.import_frame,-1,0.15,True)
    
    close.place_forget()
    reset_menu_layers()

    selected_songdata = all_songs[songframe_option_index]
    
    selected_song_title = selected_songdata[2]
    selected_song_base_title, _ = os.path.splitext(selected_song_title)
    author = None

    for song_data in library_data:
        if song_data["name"] == selected_song_title:
            author = song_data["uploader"]

    if not author:
        author = safeload_song(selected_song_title,get_artist=True)[3]


    query = sub.format_search_query(selected_song_base_title, author)
    threading.Thread(target=download_subitles_thread,args=(query,selected_song_title)).start()

def get_creator_by_songname(name:str) -> str|None: #wooaaahhhohoh where did that come from? i dunno but it looks cool as hell
    for data in library_data:
        if data["name"] == name:
            return data["uploader"]

def go_to_creator_song_option():
    song_name = all_songs[songframe_option_index][2]
    creator_name = get_creator_by_songname(song_name)

    if creator_name:
        co_menu(custom_creator=creator_name)
    
song_options_frame = ctk.CTkFrame(root,fg_color="#000000",corner_radius=8,width=100,height=150, bg_color="#171717")

song_options_rename = ctk.CTkButton(song_options_frame,text="✏️ Rename",width=90,fg_color="#000000",hover_color="#151515",command=open_rename_menu)
song_options_remove = ctk.CTkButton(song_options_frame,text="❌ Remove",width=90,fg_color="#000000",hover_color="#151515",command=remove_song_from_cdir)
song_options_go_to_artist = ctk.CTkButton(song_options_frame,text="🎵 Go to Artist",width=90,fg_color="#000000",hover_color="#151515",command=go_to_creator_song_option)
song_options_subtitle_download = ctk.CTkButton(song_options_frame,text="Download\nSubtitles", image=download_sub_image, width=90,fg_color="#000000",hover_color="#151515",command=start_download_subtitle_menu)

song_options_rename.pack(padx=5,pady=(10,5)) #theese 2 will always be there
song_options_remove.pack(padx=5,pady=(0,5))

pywinstyles.set_opacity(song_options_frame,color="#171717")

def check_leave(event):
    widget = event.widget
    mx, my = event.x_root, event.y_root

    x1 = widget.winfo_rootx()
    y1 = widget.winfo_rooty()
    x2 = x1 + widget.winfo_width()
    y2 = y1 + widget.winfo_height()

    #box bound- hmm... i suppose this actually works pretty well...
    if not (x1 <= mx <= x2 and y1 <= my <= y2):
        song_options_frame.place_forget()

song_options_frame.bind("<Leave>",check_leave)

def song_options_menu_summon():
    target_x = songframe_option_button.winfo_x()-100
    target_y = songframe_option_button.winfo_y()-35

    song_options_frame.place(x=target_x,y=target_y)
    song_options_frame.lift()

    selected_song = all_songs[songframe_option_index]

    song_options_go_to_artist.pack_forget()
    song_options_subtitle_download.pack_forget()

    if selected_song[1]: #virtual files dont have paths...  i guess.
        song_options_go_to_artist.pack(padx=5,pady=(0,5))
        song_options_subtitle_download.pack(padx=5,pady=(0,10))

songframe_option_index = None #the assigned index
songframe_option_button = ctk.CTkButton(root,text="",image=more_options_image,fg_color="#000000",width=30,hover_color="#0c0c0c",command=song_options_menu_summon, corner_radius=8,background_corner_colors=("#171717","#000000","#000000","#171717"))
pywinstyles.set_opacity(songframe_option_button,color="#171717")

def reset_menu_layers():
    current_subtitle.lift()
    homeframe.lift()
    song_title_frame.lift()
    directory_view_frame.lift()
    songframe_option_button.lift()
    co_backframe.lift()

    volume_frame.lift()
    bottom_options_bar.lift()
    bottom_timeline_bar.lift()

    bg_frame.lift()
    close.lift()
    
    musicmenu.lift()

    if library_open:
        library_menu_button.lift()
    library_menu_frame.lift()

    external_import_menu.lift()
    rename_frame.lift()
    delete_frame.lift()
    settmenu.lift()
    subtitles.import_frame.lift()
    
reset_menu_layers()

def enter_songframe(event=None, index=None): #assign the option menu to a index, will be updated with update songframes
    global songframe_option_index
    songframe_option_index = index

    song_options_frame.place_forget()

    root.configure(cursor="hand2")
    
def leave_songframe(event=None):
    global songframe_option_index
    root.configure(cursor="arrow")
    songframe_option_index = None
    songframe_option_button.place_forget()
   

def bind_leave_cursor(event=None):
    root.configure(cursor="arrow")

def hover_enter_recent_songframe(event):
    event.configure(fg_color="#464646")
    root.configure(cursor="hand2")

def hover_leave_recent_songframe(event):
    event.configure(fg_color="#2B2B2B")
    root.configure(cursor="arrow")

def create_recents_songframes(spaceing=10):  
    for i in range(len(all_songs)): #use the filtered one
        _,_,songname, _ = all_songs[i]

        songlabel = ctk.CTkLabel(recent_songs_frame, text=sanatize_UI_songname(songname), font=(GLOBAL_FONT, 20, "bold"), corner_radius=5,fg_color="#2B2B2B",width=625,anchor="w")
        songlabel.pack(padx=10,pady=5,anchor="w")
        
        recent_frames.append(songlabel) 
        
        #UI BUTTON ANIMATIONS
        songlabel.bind("<Button-1>", lambda event, idx=i: bind_songframe_button_thing(idx))

        songlabel.bind("<Enter>", lambda event, widget=songlabel: hover_enter_recent_songframe(widget))
        songlabel.bind("<Leave>",  lambda event, widget=songlabel: hover_leave_recent_songframe(widget))

def create_songframes():  
    for i in range(len(all_songs)): #use the filtered one
        _,_,songname, _ = all_songs[i]

        song_frame, image_label, title_label = songframe_template(songname)

        image_label.ctkimage = ctk.CTkImage(all_songs[i][0],size=all_songs[i][0].size)
        image_label.configure(image=image_label.ctkimage)

        song_frames.append((song_frame, image_label, title_label))
        
        image_label.bind("<Button-1>", lambda event, idx=i: bind_songframe_button_thing(idx))
        title_label.bind("<Button-1>", lambda event, idx=i: bind_songframe_button_thing(idx))
        image_label.bind("<Enter>", lambda event, idx=i:enter_songframe(event,idx))
        title_label.bind("<Enter>", lambda event, idx=i:enter_songframe(event,idx))
        image_label.bind("<Leave>", bind_leave_cursor)
        title_label.bind("<Leave>",bind_leave_cursor)

    if GLOBAL_MUSIC_DIR != BASE_DIR: # if its changed   oommgg this is SOOO mUCH BETTER then the last one
        print(GLOBAL_MUSIC_DIR)
        all_gdirnames = GLOBAL_MUSIC_DIR.split("\\")
        gdirlen = len(all_gdirnames)

        short_gdirname = f".../{all_gdirnames[gdirlen-2]} / {all_gdirnames[gdirlen-1]}"

        back_frame, back_image_label, back_title_label = songframe_template("<< Back")
        dir_frame, image_label, title_label = songframe_template(short_gdirname)

        dir_frame.configure(fg_color="black")
        title_label.configure(fg_color="black")

        song_frames.append((back_frame, image_label, back_title_label))
        song_frames.append((dir_frame, image_label, title_label))

        back_image_label.bind("<Button-1>", lambda event, idx="back": bind_songframe_button_thing(idx))
        back_title_label.bind("<Button-1>", lambda event, idx="back": bind_songframe_button_thing(idx))
        apply_hover_effects(back_image_label)
        apply_hover_effects(back_image_label)

    reset_menu_layers()

    

#THE NEW DIRECTORY THINGY FORMAT:
#ok so i think how ima do this is we have a bunch of items, all with the name of the directory. so:


'''example = {
    "music/stuff":["song.mp3","othersong.mp3"],
    "music/stuff/more stuff":["song.mp3","othersong.mp3"], #un-string this if u want teh colors
    "music/things":["song.mp3","othersong.mp3"]
}'''

#the optimization is mid but this isnt that bad, since each of those have a list of all the song names, 
#i spefically chose this over assigning each individual song its own direcoty cuz that would suck.

#'oh but if we wanna reserve the old format how do we know where its be??'

#first of all, who is "we"? secondly-   i uh.. i havent thought that far yet.. actually....       shi,  
# i mean we could start the library thing on startup but i dont wanna, since its SLOW.

#OR WE gets a SECOND list the the UI reads from then its first needed but is locally referred to when songs are needed! 

#AH-HA! I GOT IT! ahh... yup.  mm.. alright, well i gotta go that now... hughhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhhh

#edit: somehow- os.walk fits this format like... perfectly.... what.
#edit #2 - we cant actually do that second list thing you BAFOON. haveing an entire list containing EACH DIRECTORY??? DO YOU KNOW HOW EXPENSIVE THAT WOULD BE??? NO??   VERY.    VERY EXPENSIVE.

def get_average_color(img: Image.Image):
    small = img.resize((1, 1), Image.Resampling.LANCZOS)
    return small.getpixel((0, 0))

def update_songframes(spaceing=15):
    for i in range(len(song_frames)):
        song_frame, image_label, _ = song_frames[i]

        offset = (i - RENDER_INDEX)
        norm = offset * 0.25  # normalized angle
        curve = math.cos(norm)
        
        relative_y = offset * spaceing / 100
        relative_x = (0.6 + curve * 0.12)

        if relative_y > -0.2 and relative_y < 1.2:
            if PLAYING_INDEX == i:
                song_frame.place(relx=relative_x, relwidth=0.4, rely=relative_y,x=playing_xoffset)
            else:
                song_frame.place(relx=relative_x, relwidth=0.4, rely=relative_y,x=0)
        else:
            song_frame.place_forget()

        if songframe_option_index != None and i == songframe_option_index and PLAYING_INDEX == songframe_option_index:
            songframe_option_button.place(relx=relative_x, rely=relative_y,x=(-5)+playing_xoffset)
        if songframe_option_index != None and i == songframe_option_index and PLAYING_INDEX != songframe_option_index:
            songframe_option_button.place(relx=relative_x, rely=relative_y,x=(-5))

        if songframe_option_index == None:
            songframe_option_button.place_forget()
     

def apply_theme(fg_color, border_color, border_width, hover_accent,slider_button,slider_track,slider_bg):
    frames = [bottom_timeline_bar,bottom_options_bar,volume_frame,musicmenu,bookmark_menu,yt_import_frame,spotify_import_frame,]
    for frame in frames:
        frame.configure(fg_color=fg_color,bg_color=border_color,border_color=border_color,border_width=border_width+1)

    buttons = [seek_next_song_butt,settings_button,pause_butt,add_bookmark_button,import_youtube_button,restart_song_button,seek_next_song_butt,seek_previous_song_butt,bookmark_manager_button,random_song_butt,add_music_butt]
    for button in buttons:
        button.configure(fg_color=fg_color,hover_color=hover_accent)    

    volume_slider.configure(button_color=slider_button,progress_color=slider_track,fg_color=slider_bg)
    timeline_slider.configure(button_color=slider_button,progress_color=slider_track,fg_color=slider_bg)

#apply_theme("#2B2B2B","#474747",1,"#1A1A1A","#1F6AA5","#AAB0B5","#4A4D50") #default
#apply_theme("#FFFFFF","#FFFFFF",1,"#FFFFFF","#FFFFFF","#FFFFFF","#FFFFFF")

def rgb_to_hex(rgb):
    r, g, b, _ = rgb
    return f"#{r:02x}{g:02x}{b:02x}"

def scroll_wheel(event):
    global FOCUS_INDEX

    delta = event.delta

    if delta > 0:
        FOCUS_INDEX -= 1
    else:
        FOCUS_INDEX += 1

    # clamp to valid range
    FOCUS_INDEX = max(0, min(len(all_songs)-1, FOCUS_INDEX))

    # update button color           - what was this for again?   i forgot.. 
    #huh- like 5 versions later and i remembered.   wait- no i don't.. why am i writing this

def animate_widget_x(widget, start, end, target_state=None, time=0,duration=50):
    if time <= duration:
        if target_state != focus_step:
            widget.place(x=end)
            return
        
        widget.place(x=cubic_out(time/duration,start,end))
        
        time += 1
        root.after(16,lambda:animate_widget_x(widget, start, end, target_state, time, duration))

def focus_animation(focused):
    root.geometry("700x400")

    if play_focus_animations_check.get():
        if focused:
            animate_widget_x(bottom_options_bar,-300,0, focus_step)
            animate_widget_x(bottom_timeline_bar,-390,0, focus_step)
            animate_widget_x(volume_frame,-40,0, focus_step)

            if current_view_mode == "playlists":
                animate_widget_x(song_title_frame,-730,30, focus_step)
                animate_widget_x(directory_view_frame,200,30, focus_step)
                
                if not library_open:
                    animate_widget_x(library_menu_button,-30,0, focus_step)

        else:
            animate_widget_x(bottom_options_bar,0,-300, focus_step)
            animate_widget_x(bottom_timeline_bar,0,-390, focus_step)
            animate_widget_x(volume_frame,0,-40,focus_step)

            if current_view_mode == "playlists":
                animate_widget_x(song_title_frame,30,-730, focus_step)
                animate_widget_x(directory_view_frame,30,200, focus_step)

                if not library_open:
                    animate_widget_x(library_menu_button,0,-30, focus_step)

def calulate_seconds_strtime(seconds):
    seconds = int(seconds)
    m = seconds // 60
    s = seconds % 60
    return f"{m}:{s:02d}"

focus_step = "focused"
playback_counted = False

def interpolate_render_index(): # change the focus index as much as you want, BECAUSE I USED TO USE SCRATCH!!! AH HA HA HA HA
    global FOCUS_INDEX
    global RENDER_INDEX
    global PLAYING_INDEX
    global playback_counted
    global focus_step

    if not pause_state.get() and current_music_lenght != 0: # if true /= unpaused
        current_s = get_current_track_pos()

        #if current_music_lenght >= current_s*1000:
        slider_value = current_s / (current_music_lenght / 1000)

        strtime = f"{calulate_seconds_strtime(current_s)} / {calulate_seconds_strtime(current_music_lenght//1000)}"

        timelime_label.configure(text=strtime)
        timeline_slider.set(slider_value)

        miniplayer_interface.timeline_details.configure(text=strtime)
        miniplayer_interface.timeline_slider.set(slider_value)
        

        current_lenght = (current_music_lenght//1000)+1

        percentage_listened = (current_s/current_lenght)*100
        if percentage_listened > 80 and not playback_counted:
            playback_counted = True
            for data in library_data:
                if data["name"] == CURRENT_TRACKDATA[2]:
                    data["playback"] += 1
                    break
            print("completed song!")

        if current_lenght <= current_s: # when audio is done
            #LOOPING
            if after_song_mode.get() == "Loop":
                currentsongdir = CURRENT_TRACKDATA[1]
                select_song(songdir=currentsongdir)

            #WAITING
            if after_song_mode.get() == "Wait":
                PLAYING_INDEX = None
                currentsongdir = CURRENT_TRACKDATA[1]

                mixer.music.play(start=1)
                manage_pause(True)
                threading.Thread(target=update_presence,args=("  ","Choosing a song...")).start()

            #SHUFFLE

            if after_song_mode.get() == "Shuffle":
                random_song() # after all of that pain, this just happens

            if after_song_mode.get() == "Next":
                skip_next_song()
    
    if root.state() == "normal" and root.focus_get() != None:
        distance = FOCUS_INDEX - RENDER_INDEX - 4

        RENDER_INDEX += (distance / max(1,scroll_speed_slider.get()*100))

        root.after(0,update_songframes)
        if focus_step == "unfocused":
            focus_step = "focused"
            focus_animation(focused=True)
    else:
        if focus_step == "focused":
            focus_step = "trans"

        if focus_step == "trans":
            focus_step = "unfocused"
            focus_animation(focused=False)

    if show_miniplayer_check.get():
        mini_player.lift()

    root.after(16,interpolate_render_index)

def find_current_subtitle_index():
    current_s = get_current_track_pos()*1000
    for i in range(len(current_subtitle.lyrics)):
        data = current_subtitle.lyrics[i]
        if data["start"] >= current_s:
            return i
    return len(current_subtitle.lyrics)

def subtitle_loop():
    subtitles_avalable = current_subtitle.lyrics != []
    
    if subtitles_avalable:
        current_index = find_current_subtitle_index()
        current_subtitle.FOCUS_INDEX = current_index
        miniplayer_interface.subtitle_renderer.FOCUS_INDEX = current_index

        #if focus_step == "focused": #later ill make it not update if it's minimized - cuz if ur not slectin it it wont go off..
        current_subtitle.step_interpolation()
        current_subtitle.update_widgets()

        if miniplayer_interface.is_expanded:
            miniplayer_interface.subtitle_renderer.step_interpolation()
            miniplayer_interface.subtitle_renderer.update_widgets()
        
        
    if not subtitles_avalable:
        delay = 500
    elif focus_step == "focused":
        delay = 32
    elif miniplayer_interface.is_expanded:
        delay = 32
    else:
        delay = 50

    root.after(delay, subtitle_loop)

def hide_console():
    ctypes.windll.kernel32.FreeConsole()


def keyrelease(event):
    global focus_step, FOCUS_INDEX
    key = event.keysym
    #print(key) #uncomment if you want the keycodes

    if (key == "BackSpace" or key == "Escape") and GLOBAL_MUSIC_DIR != BASE_DIR and not in_menu:
        bind_songframe_button_thing("back")

    if not in_menu:
        if key == "Up":
            skip_backwards_song()
        if key == "Down":
            skip_next_song()  
        if key == "space":
            manage_pause()
        if key == "Tab" and current_view_mode == "playlists":
            toggle_libary_menu()
        if key == "Return":
            random_song()
        if key == "minus":
            volume_slider.set(volume_slider.get()-0.1)
            set_volume_slider()
        if key == "r":
            reload_current_directory_ui()
        if key == "equal":
            volume_slider.set(volume_slider.get()+0.1)
            set_volume_slider()
        if key == "f":
            if PLAYING_INDEX:
                FOCUS_INDEX = PLAYING_INDEX
        if key == "h":
            if focus_step == "focused":
                focus_animation(focused=False) 

    if key == "7":
        show_console()

def safe_save_appdata(path, value):
    try:
        with open(file=path, mode="w", encoding="utf-8") as f:
            f.write(value)
        print(f"✅successfully saved {path}")
    except Exception as e:
        print(f"❌ failed to save file: {path} due to the following exception: \n{e}")

#------------------------------
# UI INITS------------------------------
profile_import_menu(yt_import_frame) #make the import menu start on the youtube frame

root.bind("<MouseWheel>",scroll_wheel)
root.bind("<KeyRelease>",keyrelease)

def kickstart_song_systems():
    root.after(0,create_songframes)
    root.after(1,interpolate_render_index)
    root.after(1,subtitle_loop)

init_passes()

reload_all_lib_songs()
compile_music_cache()

if is_new_user:
    startingtext = ctk.CTkLabel(root,text="Welcome to Placeify! To get started, click  on the '+' button!") #eh ill do this later
    #startingtext.place(relx=0.1,rely=0.5)

    changelogs.show_startscreen(root,ctk.CTkImage(Image.open(resource_path("assets/placeify.png")),size=(60,60)),kickstart_song_systems,APP_VERSION,get_exe_path())
else:
    kickstart_song_systems()

pywinstyles.apply_style(root, "optimised")
pywinstyles.change_title_color(root,"#FF8000")
pywinstyles.change_border_color(root, color="#000000")

root.iconbitmap(placeify_ico)
root.mainloop()

print(" SHUTDOWN -------------------------------------------------")

try:
    rpc_loop.call_soon_threadsafe(rpc_loop.stop)
except:
    pass

mixer.music.stop()
mixer.music.unload()

mutinstance.running = False

save_settings()
safe_save_appdata(bookmarks_path, json.dumps(bookmarks))
safe_save_appdata(directorys_path, json.dumps(song_directorys))
safe_save_appdata(recents_path, json.dumps(recent_songs))
safe_save_appdata(library_path, json.dumps(library_data))
