# uphabits

Lembretes que ocupam a tela inteira, por cima de qualquer app, para ajudar a construir hábitos no Linux. Funciona sem internet.

![Tela cheia perguntando quando será o primeiro bloco do dia](docs/images/pergunta.png)

## O que ele faz

- **Meta diária:** você define quantos blocos quer fazer por dia, como 3 de 1h de estudo, e decide na hora quando cada um começa. Enquanto não houver um horário marcado, ele pergunta.
- **Avisos** 10 e 5 minutos antes, para dar tempo de se preparar.
- **Pausa por intervalo:** depois de um tempo de uso do computador, ele chama você para levantar. Se você já se afastou, a contagem recomeça.
- **Constância:** calendário dos blocos feitos e sequência de dias com a meta cumprida.

Se você trocar de janela sem responder, a tela volta. Para uma reunião, use "Pausar por 1 hora" no menu.

## Instalar

Baixe o `.AppImage` na página de releases e dê permissão de execução:

```sh
chmod +x uphabits-*.AppImage
./uphabits-*.AppImage
```

Na primeira abertura, ele se adiciona ao menu de aplicativos e passa a iniciar com o computador. Se você mover o arquivo, abra-o de novo uma vez para atualizar os atalhos. O início automático pode ser desligado no menu.

Requisitos: Linux x86_64 com Wayland ou X11 e glibc 2.39 ou mais recente (Fedora 40, Ubuntu 24.04 e posteriores). Testado no GNOME. Em outros ambientes, a tela cheia pode não passar à frente dos outros apps, e a pausa por intervalo conta tempo corrido em vez de uso.

Os dados ficam em `~/.local/share/uphabits/`.

## Desenvolver

Com Python 3.12+, PyGObject, GTK 4.14+ e libadwaita 1.5+:

```sh
python3 -m uphabits                                  # abrir
python3 -m unittest discover -s tests -t .           # testes das regras
APP="python3 -m uphabits" PYTHONPATH=$PWD \
  tests/desktop/isolated.sh build/teste tests/desktop/answers.sh   # telas, em um GNOME isolado
packaging/build.sh                                   # AppImage, com Podman
```

Para publicar uma versão, atualize `__version__` em `uphabits/__init__.py` e envie a tag correspondente, como `v0.1.0`.

## Licença

[MIT](LICENSE)
