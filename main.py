import json
import time
import uuid
from base64 import b64decode
from pathlib import Path
import re

from jnius import autoclass
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.utils import get_color_from_hex as cor

from painel import PANEL, clean_plate, panel_host, write


PANDENOR = "pandenor.ddns.net"
TEMAPE = "agendamento.temape.com.br"

# Logotipo da Temape, incluindo a identificação sob o nome.
TEMAPE_PNG = """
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
"""

PRETO = "#000000"
FUNDO_PAINEL = "#fafafb"
VERDE = "#268600"
FUNDO_VERDE = "#d0f7c7"

CORES_COMUNS = {
    "EntradaAutorizada": VERDE,
    "EntrouTerminal": VERDE,
    "SaidaLiberada": VERDE,
    "Iniciada": VERDE,
    "NaoDefinido": "#848484",
    "NaoIniciada": "#848484",
    "AgendamentoExpirado": "#848484",
    "Encerrada": "#ef5e5e",
    "Cancelada": "#ef5e5e",
    "Entrando": "#ef5e5e",
    "Carregando": "#ef5e5e",
    "Descarregando": "#ef5e5e",
}

CORES_PANDENOR = {
    **CORES_COMUNS,
    "AguardandoPrecheck": "#ffa500",
    "AguardandoPrecheckPrioritario": "#feb300",
    "AguardandoAutorizacao": "#ffd400",
    "NaoCompareceu": "#c10000",
    "AguardandoValidacaoExterna": "#993399",
    "AguardandoPesagemInicial": "#feb300",
    "AguardandoPesagemFinal": "#feb300",
    "AguardandoPesagem": "#feb300",
    "Saindo": "#ef5e5e",
    "EmVistoria": "#feb300",
    "VistoriaSaida": "#ef5e5e",
}

CORES_TEMAPE = {
    **CORES_COMUNS,
    "NaoCompareceu": "#ef5e5e",
    "AguardandoValidacaoExterna": "#6a3b93",
    "EmVistoria": "#c10000",
}

PALETAS = {PANDENOR: CORES_PANDENOR, TEMAPE: CORES_TEMAPE}


class MonitorPatioApp(App):
    def build(self):
        Window.clearcolor = cor("#0b1324")
        self.pasta = Path(self.user_data_dir)
        self.arquivo_sessao = self.pasta / "sessao.json"
        self.sessao = None
        if self.arquivo_sessao.exists():
            self.sessao = json.loads(self.arquivo_sessao.read_text())
        self.pendentes = {}
        self.ultima_lista = None

        logo_temape = self.pasta / "temape-marca.png"
        logo_temape.write_bytes(b64decode(TEMAPE_PNG))
        self.logos = {PANDENOR: "pandenor.png", TEMAPE: str(logo_temape)}

        tela = ScrollView()
        self.caixa = BoxLayout(
            orientation="vertical", padding=dp(16), spacing=dp(8),
            size_hint_y=None
        )
        self.caixa.bind(minimum_height=self.caixa.setter("height"))
        tela.add_widget(self.caixa)

        self.logo = Image(size_hint_y=None, height=dp(60))
        self.caixa.add_widget(self.logo)
        self.titulo = self.rotulo("", 22, 48)
        self.rotulo("Link do painel", 14, 24)
        self.url = self.campo(self.sessao.get("url", PANEL) if self.sessao else PANEL)
        self.url.bind(text=self.mostrar_marca)
        self.mostrar_marca(self.url, self.url.text)

        self.rotulo("Placa monitorada", 14, 24)
        self.placa = self.campo(self.sessao["plate"] if self.sessao else "QYW2J54")
        self.mensagem = self.rotulo("", 16, 60)
        self.iniciar = self.botao("INICIAR MONITORAMENTO", self.comecar)
        self.silenciar = self.botao("ENCERRAR ALARME", self.encerrar_alarme)
        self.silenciar.background_color = cor("#147b55")
        self.parar = self.botao("Parar monitoramento", self.encerrar)

        self.linhas = BoxLayout(orientation="vertical", size_hint_y=None)
        self.linhas.bind(minimum_height=self.linhas.setter("height"))
        self.caixa.add_widget(self.linhas)
        self.atualizar()
        Clock.schedule_interval(self.atualizar, 0.5)
        return tela

    def rotulo(self, texto, tamanho, altura, destino=None):
        label = Label(
            text=texto, font_size=dp(tamanho), size_hint_y=None,
            height=dp(altura), halign="center", valign="middle"
        )
        label.bind(size=lambda widget, valor: setattr(widget, "text_size", valor))
        (destino if destino is not None else self.caixa).add_widget(label)
        return label

    def campo(self, texto):
        campo = TextInput(text=texto, multiline=False, size_hint_y=None, height=dp(48))
        self.caixa.add_widget(campo)
        return campo

    def botao(self, texto, acao):
        botao = Button(
            text=texto, size_hint_y=None, height=dp(52),
            background_normal="", background_color=cor("#265778")
        )
        botao.bind(on_release=acao)
        self.caixa.add_widget(botao)
        return botao

    def mostrar_marca(self, widget, texto):
        try:
            host = panel_host(texto.strip())
        except ValueError:
            host = ""
        nome = {PANDENOR: "PANDENOR", TEMAPE: "TEMAPE"}.get(host, host)
        self.titulo.text = f"{nome} • Monitor de Pátio" if nome else "Monitor de Pátio"
        imagem = self.logos.get(host, "")
        self.logo.source = imagem
        self.logo.opacity = 1 if imagem else 0
        self.logo.height = dp(60) if imagem else 0

    def comecar(self, *_):
        placa = clean_plate(self.placa.text)
        url = self.url.text.strip()
        try:
            host = panel_host(url)
        except ValueError as erro:
            self.mensagem.text = str(erro)
            return
        if not re.fullmatch(r"[A-Z]{3}\d[A-Z0-9]\d{2}", placa):
            self.mensagem.text = "Confira os sete caracteres da placa."
            return

        pasta = self.pasta / uuid.uuid4().hex
        pasta.mkdir()
        self.sessao = {"folder": str(pasta), "plate": placa, "url": url}
        self.placa.text = placa
        try:
            atividade = autoclass("org.kivy.android.PythonActivity").mActivity
            servico = autoclass(str(atividade.getPackageName()) + ".ServicePainel")
            servico.start(
                atividade, "", "Monitor de Pátio", f"{host} • {placa}",
                json.dumps(self.sessao)
            )
            write(self.arquivo_sessao, self.sessao)
            self.mensagem.text = "Consultando painel…"
        except Exception as erro:
            self.sessao = None
            self.mensagem.text = str(erro)
        self.atualizar()

    def encerrar_alarme(self, *_):
        if self.sessao and self.pendentes:
            write(Path(self.sessao["folder"]) / "ack.json", list(self.pendentes))

    def encerrar(self, *_):
        if self.sessao:
            (Path(self.sessao["folder"]) / "stop").touch()
        self.sessao = None
        self.arquivo_sessao.unlink(missing_ok=True)
        self.linhas.clear_widgets()
        self.ultima_lista = None
        self.pendentes = {}
        self.mensagem.text = "Monitoramento encerrado."
        self.atualizar()

    def linha_painel(self, texto, tinta, fundo):
        label = self.rotulo(texto, 17, 40, self.linhas)
        label.color = cor(tinta)
        with label.canvas.before:
            Color(*cor(fundo))
            retangulo = Rectangle(pos=label.pos, size=label.size)

        def ajustar(widget, valor):
            retangulo.pos = widget.pos
            retangulo.size = widget.size

        label.bind(pos=ajustar, size=ajustar)

    def mostrar_registros(self, registros):
        self.linhas.clear_widgets()
        host = panel_host(self.sessao.get("url", PANEL))
        paleta = PALETAS.get(host, {})
        for registro in registros:
            tipo = registro["kind"]
            tinta = paleta.get(tipo, PRETO)
            destaque = registro["authorized"] or (host == TEMAPE and tipo == "EntrouTerminal")
            fundo = FUNDO_VERDE if destaque else FUNDO_PAINEL
            texto_linha = VERDE if destaque else PRETO
            self.linha_painel(
                f'{registro["agenda"]} • {self.sessao["plate"]}', texto_linha, fundo
            )
            self.linha_painel(registro["status"], VERDE if destaque else tinta, fundo)
            self.linha_painel(
                f'{registro["yard"]} {registro["nature"]}'.strip(), texto_linha, fundo
            )

    def atualizar(self, *_):
        ativo = bool(self.sessao)
        self.iniciar.disabled = self.placa.disabled = self.url.disabled = ativo
        self.parar.disabled = not ativo
        if ativo:
            arquivo = Path(self.sessao["folder"]) / "status.json"
            if arquivo.exists():
                dados = json.loads(arquivo.read_text())
                self.pendentes = dados["pending"]
                registros = dados["rows"]
                if registros != self.ultima_lista:
                    self.mostrar_registros(registros)
                    self.ultima_lista = registros

                mensagem = dados["error"] or (
                    "Painel atualizado" if registros else "Placa ausente do painel"
                )
                if time.time() - dados["beat"] > 35 and not dados["error"]:
                    mensagem = "Atualização interrompida. Reinicie o monitoramento."
                self.mensagem.text = mensagem + " • " + dados["last"]
                if self.pendentes:
                    agendas = ", ".join(r["agenda"] for r in self.pendentes.values())
                    self.mensagem.text += "\nEntrada autorizada • " + agendas
        self.silenciar.disabled = not bool(self.pendentes)

    def on_start(self):
        if autoclass("android.os.Build$VERSION").SDK_INT >= 33:
            from android.permissions import request_permissions
            request_permissions(["android.permission.POST_NOTIFICATIONS"])

    def on_pause(self):
        return True


if __name__ == "__main__":
    MonitorPatioApp().run()
