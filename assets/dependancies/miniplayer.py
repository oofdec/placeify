import customtkinter as ctk
import pywinstyles as pws

from PIL import Image
from assets.dependancies.sub import SubTitleRenderer

def truncate_string(text, limit = 125):
    if len(text) <= limit:
        return text
    
    return text[:limit] + ("..." if limit > 3 else "")

def ease_out_cubic(start, end, t):
    t = max(0, min(1, t))
    t = 1 - (1 - t) ** 3
    return start + (end - start) * t

class MiniPlayerInterface():
    def __init__(self, mini_player, restart_img, shuffle_img, GLOBAL_FONT):
        self.mini_player = mini_player

        self.mini_player_frame = ctk.CTkFrame(mini_player,corner_radius=10, fg_color="#1C1C1C",border_width=1, height=40, border_color="#F57504", bg_color="#050202") #thats just my taskbar lol
        self.mini_player_frame.place(relwidth=1,y=460)

        self.song_image_label = ctk.CTkLabel(self.mini_player_frame,text="",width=30,height=30,fg_color="transparent")
        self.song_image_label.place(x=7,y=4)

        self.title_underlined_font = ctk.CTkFont(family=GLOBAL_FONT, size=16, weight="bold", underline=True)
        self.title_regular_font = ctk.CTkFont(family=GLOBAL_FONT, size=16, weight="bold", underline=False)

        self.song_title_label = ctk.CTkLabel(self.mini_player_frame,text="Nothing playing...",height=16, font=self.title_regular_font,justify="left")
        self.song_creator_label = ctk.CTkLabel(self.mini_player_frame,text="",height=16, font=(GLOBAL_FONT,13,"normal"),justify="left",text_color="#7A7979", bg_color="#080808")
        pws.set_opacity(self.song_creator_label,color="#080808")

        self.song_title_label.bind("<Enter>", lambda e: self.hover_title_label())
        self.song_title_label.bind("<Leave>", lambda e: self.leave_title_label())
        self.song_title_label.bind("<Button-1>", lambda e: self.toggle_menu())
        
        self.song_title_label.place(x=42,y=4)
        self.song_creator_label.place(x=42,y=20)

        self.pause_button = ctk.CTkButton(self.mini_player_frame,text="▶️",fg_color="#1C1C1C", hover_color="#313131", height=30,width=10)
        self.random_button = ctk.CTkButton(self.mini_player_frame,text="",image=shuffle_img,fg_color="#1C1C1C", hover_color="#313131", height=30,width=10)
        self.restart_button = ctk.CTkButton(self.mini_player_frame,text="",image=restart_img,fg_color="#1C1C1C", hover_color="#313131", height=30,width=10)

        self.pause_button.place(y=5,x=255)
        self.random_button.place(y=5,x=285)
        self.restart_button.place(y=5,x=315)

        self.timeline_slider = ctk.CTkSlider(self.mini_player_frame)
        self.timeline_slider.place(relx=0.03,relwidth=0.94, y=40)

        self.timeline_details = ctk.CTkLabel(self.mini_player_frame,text="0:00/0:00",font=(GLOBAL_FONT,13,"bold"))
        self.timeline_details.place(relx=0.03,relwidth=0.94, y=60)
        self.timeline_slider.set(0)

        self.subtitle_frame = ctk.CTkFrame(self.mini_player_frame,height=405)
        self.subtitle_frame.place(relx=0.03,relwidth=0.94, y=85)
        self.subtitle_frame.pack_propagate(False)

        self.subtitle_info = ctk.CTkLabel(self.subtitle_frame,text="No subtitles avalable.", corner_radius=6, font=(GLOBAL_FONT,14,"bold"))
        self.subtitle_renderer = SubTitleRenderer(self.subtitle_frame, GLOBAL_FONT, subtitle_x_offset=0.01, wraplength=320, justify="left")

        self.volume_slider = ctk.CTkSlider(self.mini_player_frame, corner_radius=5)
        self.volume_slider.place(relx=0.2,relwidth=0.6, y=480)

        self.is_expanded = False
        
    def update_song(self, title:str, creator:str, image:Image):
        self.song_title_label.configure(text=truncate_string(title,22))
        self.song_creator_label.configure(text=truncate_string(creator,25))

        song_image = ctk.CTkImage(image,size=image.size)
        self.song_image_label.configure(image=song_image)

    def hover_title_label(self):
        self.song_title_label.configure(font=self.title_underlined_font)
        self.mini_player.configure(cursor="hand2")

    def leave_title_label(self):
        self.song_title_label.configure(font=self.title_regular_font)
        self.mini_player.configure(cursor="arrow")

    def animate_expand_menu(self, time=0):
        time += 1
        if time <= 30:
            height_tween = ease_out_cubic(40,500,time/30)
            position_tween = ease_out_cubic(460,0,time/30)

            self.mini_player_frame.configure(height=height_tween)
            self.mini_player_frame.place(y=position_tween)

            self.mini_player.after(16,lambda:self.animate_expand_menu(time))

    def animate_close_menu(self,time=0):
        time += 1
        if time <= 30:
            height_tween = ease_out_cubic(500,40,time/30)
            position_tween = ease_out_cubic(0,460,time/30)

            self.mini_player_frame.configure(height=height_tween)
            self.mini_player_frame.place(y=position_tween)

            self.mini_player.after(16,lambda:self.animate_close_menu(time))

    def toggle_menu(self):
        if self.is_expanded:
            self.animate_close_menu()
        else:
            self.animate_expand_menu()

        self.is_expanded = not(self.is_expanded) #toggle
