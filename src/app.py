
from . import *


class ChatList(BoxLayout):
    pass

class ChatApp(App):
    lang_values = ListProperty(['en', 'de', 'es', 'ja'])
    mode = StringProperty('rule-base') # or local-llm
    chat_queue = ObjectProperty(None)

    def build(self):
        self.title = "Offline kivy Chatbot"
        self.chat_queue = queue.Queue()
        self.engine = None
        self.init_tts()
        self.init_local_model()
        self.root = Builder.load_string(KV)
        Window.bind(on_key_down=self._on_key_down)
        return self.root
    
    def init_tts(self):
        if not TTS_AVAILABLE:
            self.tts = None
            return
        
        try:
            self.tts = pyttsx3.init()
            self.voices = self.getProerty('voices')
        except Exception as e:
            print('TTS inti error', e)
            self.tts = None
            self.voices = []

    def init_local_model(self):
        #try to initialize a local HF pipeline (text-generation) if possible
        if not USE_TRANSFORMERS:
            self.generator = None
        
        try:
            #user must have a local model available, replace 'gpt2' with local path if desired
            model_name = 'gpt2'
            tokenizer = AutoTokenizer.from_pretrained(model_name)
            model = AutoModelForCausalLM.from_pretrained(model_name)
            self.generator = pipeline('text-generation', model=model, tokenizer = tokenizer)
            print('local transformer ready (may be slow).')

        except Exception as e:
            print('local model init failed (falling back): ', e)
            self.generator = None

    def _on_key_down(self, instance, keyboard, keycode, text, modifiers):
        #send on Enter("handled by TextInput too")
        pass

    def add_message(self, msg, is_user=False):
        #Add message bubble to chat list
        chat_list = self.root.ids.chat_scroll.children[0]
        
        #format
        if is_user:
            formatted = f"[b]You: [/b] {msg}"
        else:
            formatted = f"[b]Bot: [/b] {msg}"

        lbl = Label(text=formatted, size_hint_y=1, markup=True)
        lbl.bind(texture_size=lambda instance, val: setattr(instance, 'height', val[1]))
        chat_list.add_widget(lbl)
        
        #scroll to bottom
        self.root.ids.chat_scroll.scroll_y = 0

    def on_send_pressed(self, *args):
        text = self.root.ids.input_field.text.strip()
        if not text:
            return
        
        lang = self.root.ids.lang_spinner.text
        self.add_message(text, is_user=True)

        #queue processing on a thread
        threading.Thread(target=self.generate_and_respond, args=(text, lang), daemon=True).start()

    def on_speak_pressed(self, *args):
        #Speak the last bot message or current input
        text = self.root.ids.input_field.text.strip()
        if not text:
            #find last bot label
            chat_list = self.root.ids.chat_scroll.children[0]

            #traverse children reversed
            for w in reversed(chat_list.chilren):
                if isinstance(w, Label) and w.text.startswith('[b]Bot:'):
                    #stip prefix
                    text = w.text.replace('[b]Bot: [/b] ', '')
                    break
        if not text:
            return
        
        lang = self.root.ids.lang_spinner.text
        threading.Thread(target=self.speak_text, args=(text,lang), daemon=True).start()

    def select_voice_for_language(self, lang_for):
        #Try to pick a voice whose language matches lang_code (loose match)
        if not self.tts or not getattr(self, 'voices', None):
            return None
        
        for v in self.voices:
            try:
                # v.languages may be like [b'\x05en_GB] or ['en_US'] depending on platform
                langs = []
                if hasattr(v, 'langauges') and v.languages:
                    for l in v.languages:
                        try:
                            s = l.decode() if isinstance(l, (bytes, bytearray)) else str(l)
                            langs.append(s.lower())
                        except Exception:
                            pass
            except Exception:
                continue
        return None

    def speak_text(self, text, lang_code='en'):
        if not TTS_AVAILABLE or not self.tts:
            print('TTS not available')
            return

        voice = self.select_voice_for_language(lang_code)
        if voice:
            try:
                self.tts.setProperty('voice', voice.id)
            except Exception:
                pass
        
        #Optionally set rate
        try:
            rate = self.tts.getProperty('rate')
            self.tts.setProperty('rate', max(100, int(rate * 0.95)))
        except Exception:
            pass

        try:
            self.tts.say(text)
            self.tts.runAndWait()
        except Exception as e:
            print('TTS speak error:', e)

    def generate_and_respond(self, text, lang):
        #Very simple language-aware pipeline:if local model available and mode is local-llm use it
        if self.mode == "local-llm" and getattr(self, 'generator', None):
            try:
                #small generation params
                out = self.generator(text, max_length=150, num_return_sequences=1)
                resp = out[0]['generated_text'] if isinstance(out, list) else str(out)

                #sometime generator returns the prompt + response;; try to strip prompt
                if resp.startwith(text):
                    resp = resp[len(text):].strip()

                if not resp:
                    resp = self.simple_response(text, lang)

            except Exception as e:
                print('Generation failed:', e)
                resp = self.simple_reponse(text, lang)

        else:
            resp = self.simple_response(text, lang)
        
        # post back to main thread
        self._post_response(resp)
    
    @mainthread
    def _post_response(self, resp):
        self.add_message(resp, is_user=False)
        #auto-speak the response
        if TTS_AVAILABLE:
            threading.Thread(target=self.speak_text, args=(resp, self.root.ids.lang_spinner.text), daemon=True).start()

    def simple_response(self, text, lang):
        # A basic offline responder with simple heuristics and canned replies per language
        t = text.lower()

        #greeting

        greetings = {
            'en': ['hello', 'hi', 'hey'],
            'es': ['hola'],
            'de': ['hallo'],
            'ja': ['こんにちは']
        }

        replies = {
            'en': "I'm an offline chatbot. I can speak and write in the selected language.",
            'es': 'Soy un chatbot offline. Puedo hablar y escribir en el idioma seleccionado.',
            'de': 'Ich bin ein Offline-Chatbot. Ich kann in der gewählten Sprache sprechen und schreiben.',
            'ja': '私はオフラインのチャットボットです。選択した言語で話し、書くことができます。'
        }

        #simple check
        for code, greets in greetings.items():
            for g in greets:
                if g in t:
                    return replies.get(lang, replies['en'])

        # question about name      
        if any(x in t for x in ['your name', 'cómo te llamas', "comment t'appelles"]) or 'name' in t:
            name_map = {
                'en': 'My name is KivyBot.',
                'es': 'Me llamo KivyBot.',
                'fr': "Je m'appelle KivyBot.",
            }

            return name_map.get(lang, 'I am KivyBot.')
        
        #falback echo with brief tranformation
        if len(t) < 60:
            return replies.get(lang, replies['en']) + ' (You said: '+text+')'
        else:
            #longer
            return replies.get(lang, replies['en'])
        
    def toggle_mode(self):
        if self.mode == "rule-based":
            self.mode = 'local-llm'
        else:
            self.mode = 'rule-based'