# uphabits: design

Data: 30/12/2026 · Situação: aprovado em 30/12/2026

Itens marcados com **(proposta)** foram decisões minhas, aprovadas junto com o design.

## Para que serve

Um app de lembretes para Linux que toma a tela inteira, por cima de qualquer app. O computador é o lugar de trabalho e também o das distrações; um aviso discreto é fácil de ignorar.

O primeiro uso é estudar 3 blocos de 1h por dia para um concurso. Não há horário fixo: um bloco pode começar às 9h ou às 14h, conforme o dia. O mesmo app deve servir para outros hábitos, como levantar da cadeira.

**Funciona se** nenhum dia passar sem que você decida, conscientemente, quando vai estudar ou que não vai.

## Objetivos

- Meta diária em blocos, com cada horário decidido no próprio dia.
- Tela cheia que aparece sozinha e volta se for deixada de lado.
- Avisos 10 e 5 minutos antes, para dar tempo de preparar a aula.
- Lembretes por intervalo de uso do computador.
- Registro da constância.
- Um AppImage em cada release do GitHub.

## Fora do escopo

- Internet, conta, sincronização e telemetria. O app não faz nenhuma conexão.
- Bloquear sites ou apps, ou vigiar o que é feito durante um bloco.
- Horários fixos recorrentes ("todo dia às 9h"). **(proposta)**
- Windows, macOS, `.rpm` e outros idiomas na primeira versão.

## O que seria um fracasso

- A tela não aparecer na hora marcada.
- Ficar tão fácil de dispensar que vire reflexo.
- Prender você em uma urgência: sempre há uma saída rápida, de no máximo dois cliques, que é adiar ou remarcar.
- Travar ou derrubar a sessão do GNOME.

## Abordagens consideradas

| Abordagem | A favor | Contra |
|---|---|---|
| **Python + GTK 4, sem extensão (escolhida)** | Testada no seu GNOME; aparência nativa | Telas provavelmente refeitas em outra plataforma |
| Python + Qt | Facilita Windows e macOS | Destoa do GNOME; exigiria novo teste |
| GTK 4 + extensão do GNOME | A tela nunca sai da frente | Pode quebrar a cada versão; um erro derruba a sessão |

## O que o teste mostrou

Fedora 45, GNOME 51.1, Wayland:

- Uma janela **nova** em tela cheia abre na frente e recebe o foco, mesmo com alguém digitando em outro app em tela cheia.
- Uma janela por monitor cobre todos os monitores.
- Se o foco vai para outro app, destruir as janelas e criar novas traz a tela de volta. Com verificação a cada 0,5 s e três seguidas sem foco, isso levou cerca de 2 s.
- Com a visão geral aberta, a tela não cobre nada, e recriá-la em sequência só gera janelas à toa.

Não testado: notificação urgente sobre tela cheia, sessão bloqueada, volta da suspensão, e o mesmo comportamento com o GTK embutido no AppImage.

## Tipos de hábito

**Meta diária** (ex.: estudar)

| Campo | Padrão |
|---|---|
| Nome | – |
| Blocos por dia / duração | 3 / 60 min |
| Faixa do dia | 8h às 22h |
| Dias da semana | todos **(proposta)** |
| Data-alvo (opcional, mostra a contagem regressiva) | vazio |
| Avisos de 10 e 5 min | ligados |

**Intervalo** (ex.: levantar da cadeira)

| Campo | Padrão |
|---|---|
| Nome | – |
| A cada / duração da pausa | 50 min de uso / 5 min |
| Faixa do dia, dias da semana | iguais aos da meta |
| Avisos de 10 e 5 min | desligados |

Na primeira abertura, o app oferece os dois modelos acima, prontos para editar. Nada sobre o concurso fica no código: nome e data são digitados por você. **(proposta)**

## Fluxo da meta diária

### 1. Perguntar quando

Aparece quando você está usando o computador, dentro da faixa, a meta não foi cumprida e não há horário marcado.

```
              CONCURSO · faltam 102 dias
                 Hoje: ○ ○ ○  0 de 3

               Quando é o 1º bloco?

   [ Agora ]  [ Em 30 min ]  [ Em 1h ]  [ Às __:__ ]

     Para fechar os 3 até as 22h, comece até as 19h

                 Hoje não vou estudar
```

- Limite para começar = fim da faixa − (blocos restantes × duração). Se já não couberem todos, a tela diz quantos ainda cabem, sem tom de cobrança.
- "Às" aceita apenas horários futuros, dentro da faixa e sem conflito com outro bloco marcado.
- "Hoje não vou" pede um motivo e encerra os lembretes desse hábito no dia.

### 2. Avisar antes

Notificações urgentes a 10 e a 5 minutos, com o botão "Já estou pronto, começar". A de 5 substitui a de 10, e a tela cheia remove a que restar. Se faltarem menos de 10 minutos ao marcar, sai só a de 5; com menos de 5, nenhuma. Adiar não gera novos avisos; remarcar, sim.

### 3. Na hora

```
                 CONCURSO · bloco 2 de 3
                   Está na hora.

                    [ Começar ]
          [ Adiar 5 min (restam 2) ]  [ Remarcar ]
```

Depois de dois adiamentos, só restam "Começar" e "Remarcar". Remarcar volta à pergunta do passo 1 e zera os adiamentos.

### 4. Durante o bloco

A tela sai e a contagem segue em segundo plano. A janela principal mostra o tempo restante e o botão "Interromper", que registra os minutos feitos sem contar como bloco. Não há pausa. **(proposta)**

Ficar sem mexer no computador é normal, por exemplo ao estudar em papel, e não afeta o bloco.

### 5. No fim

A tela volta com um som curto do sistema, já que você pode estar longe do monitor. **(proposta)** O bloco já está registrado, e a tela pergunta quando será o próximo. Com a meta cumprida, dá os parabéns e tem só o botão "Fechar".

## Fluxo do intervalo

O contador soma apenas uso real do computador e zera quando você se afasta por um tempo igual ao da pausa.

```
                 HORA DE LEVANTAR
              50 min seguidos sentado

               [ Vou levantar · 5 min ]
          [ Adiar 5 min (restam 2) ]  [ Pular ]
```

- "Vou levantar" mostra a contagem de 5 min em tela cheia e se fecha sozinha no fim.
- "Pular" pede um motivo e zera o contador.
- Durante um bloco, o lembrete espera. No fim do bloco, a pausa vem antes da pergunta sobre o próximo.
- **Uso real:** houve teclado ou mouse nos últimos 5 min, ou um app está impedindo a tela de apagar, como fazem os players de vídeo. Assim, assistir a uma videoaula conta como estar sentado. Tela bloqueada conta como afastado.

**Motivos (nos dois fluxos):** Reunião, Trabalho urgente, Cansaço e Outro (com texto opcional). Um clique basta. **(proposta)**

## Regras da tela cheia

- Uma tela por vez. As demais esperam na ordem: fim de bloco, pausa vencida, hora de um bloco, pergunta.
- Uma janela por monitor. As opções ficam no principal; os outros mostram só o título.
- Se perder o foco sem resposta por cerca de 1,5 s, as janelas são recriadas.
- Se a recriação não recuperar o foco, o intervalo cresce: 2, 5, 15 e depois 30 s.
- No primeiro segundo, teclado e cliques são ignorados, para que quem estava digitando não responda sem querer.
- Alt+F4 e Esc não fecham a tela.
- Com a sessão bloqueada, ela espera o desbloqueio.

## Janela principal

Abre ao clicar no ícone do app:

- **Hoje:** progresso de cada hábito, próximo horário e bloco em andamento.
- **Constância:** calendário das últimas semanas com blocos feitos por dia, sequência atual de dias com a meta cumprida e total de blocos.
- **Hábitos:** criar, editar, desativar e excluir. Excluir pede confirmação e apaga o histórico.
- **Pausar lembretes:** por 1h ou até amanhã, para reuniões e apresentações. **(proposta)**

Fechar a janela mantém o app em segundo plano. "Sair" avisa que os lembretes vão parar.

A sequência ignora dias da semana fora do hábito. Um dia com "Hoje não vou" a interrompe. **(proposta)**

## Situações especiais

| Situação | Comportamento |
|---|---|
| Suspender ou desligar durante um bloco | Ao voltar, se o fim já passou, pergunta: concluí, ou parei antes. Se não passou, o bloco segue |
| Horário marcado passou com o PC desligado | Na volta, dentro da faixa, mostra a tela "na hora"; fora dela, descarta |
| Bloco atravessa a meia-noite ou o fim da faixa | Termina normalmente e conta para o dia em que começou |
| Relógio ou fuso alterado | Os tempos são recalculados a partir dos horários gravados |
| App aberto duas vezes | A segunda abertura mostra a janela da primeira |
| Desktop sem os sinais de uso do GNOME | O intervalo conta tempo corrido, e o app informa isso na edição do hábito |
| Banco de dados ilegível | Guarda uma cópia, avisa e começa um novo |

## Construção

Nome **uphabits** (escolhido por você) e identificador `io.github.carlosmms1.uphabits`.

| Parte | Responsabilidade | Depende de |
|---|---|---|
| Regras | Decide o próximo evento a partir de hábitos, registros e hora atual | Nada de GTK ou GNOME |
| Dados | Hábitos, agenda do dia e registros em SQLite | Regras |
| Sistema | Uso, bloqueio, suspensão, notificações, início automático | D-Bus |
| Telas | Tela cheia e janela principal | GTK 4 + libadwaita |

- Dados em `~/.local/share/uphabits/`. Cada mudança é gravada na hora, para resistir a quedas de energia.
- Início automático por um arquivo em `~/.config/autostart/`, ligado por padrão e com opção de desligar. O caminho do AppImage é conferido a cada abertura.
- Só português do Brasil. Licença MIT. **(proposta)**

## Entrega

- Ao criar uma tag de versão, o GitHub Actions roda os testes, gera o AppImage x86_64 e o publica na release com seu checksum.
- O AppImage leva Python, GTK e libadwaita, e é gerado em uma base mais antiga que o Fedora 45 para rodar em mais distros. As telas só podem usar recursos presentes nas versões dessa base.
- Atualizar é baixar o novo arquivo; o app não verifica versões.
- Criar o repositório e publicar a primeira release dependem do seu ok na hora.

## Testes

- **Regras:** automatizados, com relógio simulado, cobrindo os fluxos e todas as situações especiais.
- **Tela cheia:** em GNOME isolado, repetindo os cenários do teste.
- **AppImage:** na sua sessão real, antes da primeira release.

## Ordem

1. Um AppImage mínimo com a tela cheia e uma notificação urgente. É o maior risco restante: confirma que o GTK embutido se comporta como o do sistema.
2. Regras e dados.
3. Fluxo da meta diária, já utilizável para estudar.
4. Fluxo do intervalo.
5. Constância, edição de hábitos e release.
