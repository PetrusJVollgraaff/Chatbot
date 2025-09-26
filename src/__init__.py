from kivy.app import App
from kivy.lang import Builder
from kivy.properties import StringProperty, ListProperty, ObjectProperty
from kivy.clock import mainthread
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.dropdown import DropDown
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.core.window import Window
import threading
import queue
import sys


#TTS: ppty3(offline)
try:

    import pyttsx3
    TTS_AVAILABLE = True
except Exception as e:
    print("pytt3 not available", e)
    TTS_AVAILABLE = False

# Optional local transformer (if user has installed models locally)
USE_TRANSFORMERS = False
try:
    from transformers import pipeline, AutoModelForCausalLM, AutoTokenizer
    USE_TRANSFORMERS = True
except Exception:
    USE_TRANSFORMERS = False


KV = '''
<ChatBubble@BoxLayout>:
    size_hint_y: None
    height: self.minimum_height
    padding: dp(8)
    Label:
        text: root.msg
        size_hint_x: 1
        text_size: self.width, None
        halign: 'left'
        valign: 'middle'
        markup: True
        size_hint_y: None
        height: self.texture_size[1]


<ChatScroll@ScrollView>:
    do_scroll_x: False
    ChatList:
        id: chat_list
        size_hint_y: None
        height: self.minimum_height
        orientation: 'vertical'


    BoxLayout:
        orientation: 'vertical'
        padding: dp(8)
        spacing: dp(8)


    BoxLayout:
        size_hint_y: None
        height: dp(44)
        spacing: dp(8)
        TextInput:
            id: input_field
            hint_text: 'Type a message...'
            multiline: False
            on_text_validate: app.on_send_pressed()
        Spinner:
            id: lang_spinner
            text: 'en'
            values: app.lang_values
            size_hint_x: None
            width: dp(80)
        Button:
            text: 'Speak'
            size_hint_x: None
            width: dp(80)
            on_press: app.on_speak_pressed()
        Button:
            text: 'Send'
            size_hint_x: None
            width: dp(80)
            on_press: app.on_send_pressed()


    ChatScroll:
        id: chat_scroll


    BoxLayout:
        size_hint_y: None
        height: dp(28)
        Label:
            text: 'Mode: ' + app.mode
            size_hint_x: 1
        Button:
            text: 'Toggle Mode'
            size_hint_x: None
            width: dp(120)
            on_press: app.toggle_mode()
'''

from . import app