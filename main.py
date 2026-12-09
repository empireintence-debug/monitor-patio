import json
import re
import time
import uuid
from pathlib import Path
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.image import Image
from kivy.uix.textinput import TextInput
from kivy.utils import get_color_from_hex as color
from jnius import autoclass
from painel import PANEL, write

class MonitorPatioApp(App):
    def build(self):
        Window.clearcolor = color("#0B1324")
        self.pointer = Path(self.user_data_dir)/"sessao.json"
        self.session = json.loads(self.pointer.read_text()) if self.pointer.exists() else None
        self.pending = {}
        view = ScrollView()
        self.box = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(8), size_hint_y=None)
        self.box.bind(minimum_height=self.box.setter("height"))
        view.add_widget(self.box)
        self.box.add_widget(Image(source="pandenor.png", size_hint_y=None,height=dp(60)))
        self.label("PANDENOR • Monitor de Pátio", 22, 44)
        self.label("Link do painel", 14, 24)
        self.url = self.field(PANEL)
        self.label("Placa monitorada", 14, 24)
        self.plate = self.field(self.session["plate"] if self.session else "UHP5E97")
        self.message = self.label("", 16, 56)
        self.start = self.button("INICIAR MONITORAMENTO", self.begin)
        self.ack = self.button("ENCERRAR ALARME", self.silence)
        self.ack.background_color = color("#147B55")
        self.stop = self.button("Parar monitoramento", self.end)
        self.rows = BoxLayout(orientation="vertical",size_hint_y=None)
        self.rows.bind(minimum_height=self.rows.setter("height"))
        self.box.add_widget(self.rows)
        self.snapshot = None
        self.update()
        Clock.schedule_interval(self.update, .5)
        return view

    def label(self,text,size,height,target=None):
        w=Label(text=text,font_size=dp(size),size_hint_y=None,height=dp(height),halign="center",valign="middle")
        w.bind(size=lambda obj,val:setattr(obj,"text_size",val))
        (target or self.box).add_widget(w)
        return w

    def field(self,text):
        w=TextInput(text=text,multiline=False,size_hint_y=None,height=dp(48))
        self.box.add_widget(w)
        return w

    def button(self,text,fn):
        w=Button(text=text,size_hint_y=None,height=dp(52),background_normal="",background_color=color("#265778"))
        w.bind(on_release=fn)
        self.box.add_widget(w)
        return w

    def begin(self,*_):
        plate = re.sub(r"[\s-]","",self.plate.text.upper())
        if self.url.text.strip().rstrip("/") != PANEL or not re.fullmatch(r"[A-Z]{3}\d[A-Z0-9]\d{2}",plate):
            self.message.text="Use o link da PANDENOR e confira a placa."
            return
        folder = Path(self.user_data_dir)/uuid.uuid4().hex
        folder.mkdir()
        self.session=dict(folder=str(folder),plate=plate)
        self.plate.text=plate
        try:
            activity=autoclass("org.kivy.android.PythonActivity").mActivity
            service=autoclass(str(activity.getPackageName())+".ServicePainel")
            service.start(activity,"","Monitor de Pátio","PANDENOR • "+plate,json.dumps(self.session))
            write(self.pointer,self.session)
            self.message.text="Consultando painel…"
        except Exception as exc:
            self.session=None
            self.message.text=str(exc)
        self.update()

    def silence(self,*_):
        if self.pending:
            write(Path(self.session["folder"])/"ack.json",list(self.pending))

    def end(self,*_):
        if self.session:
            (Path(self.session["folder"])/"stop").touch()
        self.session=None
        self.pointer.unlink(missing_ok=True)
        self.rows.clear_widgets()
        self.snapshot=None
        self.pending={}
        self.message.text="Monitoramento encerrado."
        self.update()

    def update(self,*_):
        active=bool(self.session)
        self.start.disabled=self.plate.disabled=self.url.disabled=active
        self.stop.disabled=not active
        if active:
            path=Path(self.session["folder"])/"status.json"
            if path.exists():
                data=json.loads(path.read_text())
                self.pending=data["pending"]
                rows=data["rows"]
                if rows!=self.snapshot:
                    self.rows.clear_widgets()
                    for row in rows:
                        w=self.label(row["agenda"]+" • "+self.session["plate"]+"\n"+row["status"]+"\n"+row["yard"]+" "+row["nature"],18,88,self.rows)
                        tint={"EntradaAutorizada":"#69EA9B","AguardandoPrecheck":"#FFBA55","AguardandoValidacaoExterna":"#DDAAFF"}
                        w.color=color(tint.get(row["kind"],"#FFFFFF"))
                    self.snapshot=rows
                info=data["error"] or ("Painel atualizado" if rows else "Placa ausente do painel")
                if time.time()-data["beat"]>35 and not data["error"]:
                    info="Atualização interrompida. Reinicie o monitoramento."
                self.message.text=info+" • "+data["last"]
                if self.pending:
                    self.message.text+="\nEntrada autorizada • "+", ".join(r["agenda"] for r in self.pending.values())
        self.ack.disabled=not bool(self.pending)

    def on_start(self):
        if autoclass("android.os.Build$VERSION").SDK_INT>=33:
            from android.permissions import request_permissions
            request_permissions(["android.permission.POST_NOTIFICATIONS"])

    def on_pause(self):
        return True

if __name__=="__main__":
    MonitorPatioApp().run()
