# Consulta de Fichas de Matrícula

Site interno para um cartório de registro de imóveis: o atendente digita o número da matrícula
e vê na hora a ficha digitalizada (PDF), sem depender de pasta compartilhada na rede.

Feito em **Python puro** (só a biblioteca padrão, nada para instalar além do Python) com uma página
em HTML, CSS e JavaScript sem frameworks. Roda como tarefa agendada no servidor Windows onde as
fichas já estão.

**[▶ Ver a demonstração ao vivo](https://romario-rodrigues.github.io/consultas-fichas/)**
(fichas fictícias; experimente `1234`, `matrícula 01234`, `1001 b` ou `10800`)

![Resultado da busca](docs/resultado.png)

> As capturas e a demonstração usam fichas fictícias.

## O problema

As fichas de matrícula digitalizadas ficavam numa pasta compartilhada com milhares de PDFs. Achar
uma ficha pelo Explorer era lento, e muitos computadores com Windows 11 não abriam o compartilhamento
(o Windows 11 exige assinatura SMB e recusa o acesso como convidado). O site resolve as duas coisas:
a busca é instantânea e o acesso é pelo navegador.

## Funcionalidades

- **Busca tolerante** pelo número: `1234`, `01234`, `mat 1234`, `matrícula 1234`, `1001-A`, `1001 a`.
- **Índice em memória** de todos os PDFs, refeito a cada 10 minutos (arquivos novos ou renomeados
  aparecem sozinhos). Se a pasta ficar inacessível, o índice anterior é mantido.
- **Visualização no próprio site**, com botões para abrir em nova aba e baixar. Cópias do mesmo
  número (`MATRICULA 1234 (2).pdf`) aparecem marcadas.
- **Histórico das últimas matrículas** consultadas, salvo no navegador de cada computador,
  na tela inicial e ao lado do resultado.
- **Botão Início** e suporte ao "voltar" do navegador; cada matrícula tem endereço próprio
  (`/?m=1234`), que dá para salvar nos favoritos ou mandar para um colega.
- **Somente leitura e seguro por padrão**: só responde a IPs das redes configuradas, só serve
  arquivos que estão no índice (nenhum caminho vem do navegador) e não grava nada na pasta das fichas.
- **Registro de consultas** em CSV mensal (data, IP, matrícula buscada, arquivo aberto ou baixado).

![Tela inicial com histórico](docs/inicio.png)

## Arquivos

| Arquivo | Para quê |
|---|---|
| `app.py` | Servidor HTTP: indexa a pasta, responde a busca (`/api/buscar`) e serve os PDFs |
| `pagina.html` | A tela de busca (HTML, CSS e JavaScript num arquivo só) |
| `config.exemplo.json` | Modelo de configuração |
| `instalar.ps1` | Instala no servidor Windows: firewall, tarefa agendada e teste |
| `iniciar.bat` | Roda manualmente, para testes |
| `gerar_demo.py` | Gera a demonstração estática em `docs/` |
| `docs/` | Demonstração publicada no GitHub Pages (e as capturas deste README) |

## Demonstração (GitHub Pages)

A demonstração usa a mesma `pagina.html` do site. Como o GitHub Pages não roda Python, o
`docs/demo.js` faz o papel do servidor: responde `api/status` e `api/buscar` no próprio navegador,
com a mesma regra de busca e ordenação do `app.py`, a partir do `docs/indice.json`. As fichas em
`docs/pdf/` são PDFs fictícios gerados pelo `gerar_demo.py`.

Depois de mudar a `pagina.html`, gere a demonstração de novo:

```
python gerar_demo.py
```

## Configuração

Copie `config.exemplo.json` para `config.json` e ajuste:

| Campo | Exemplo | |
|---|---|---|
| `nome_instituicao` | `"Cartório de Registro de Imóveis"` | Aparece no topo, na aba e no rodapé |
| `descricao_instituicao` | `"Comarca de ..."` | Rodapé (pode ficar vazio) |
| `pasta_fichas` | `"D:\\FICHAS"` | Pasta com os PDFs (subpastas incluídas) |
| `porta` | `8080` | |
| `redes_permitidas` | `["192.168.0.0/24", "127.0.0.1/32"]` | Só esses IPs acessam |
| `reindexar_minutos` | `10` | |

Os PDFs devem se chamar `MATRICULA <número><sufixo>.pdf` (por exemplo `MATRICULA 1234.pdf`,
`MATRICULA 1001-A.pdf`, `MATRICULA 1180 (2).pdf`).

A logo e o ícone são opcionais: coloque `static/logo.png` e `static/icone.png`. Sem eles, o topo
mostra o nome da instituição em texto. O `config.json`, a logo e os logs não vão para o git.

## Rodar

```
python app.py
```

e acesse `http://IP-DA-MAQUINA:8080`. Para ver a versão no ar: `http://IP-DA-MAQUINA:8080/api/status`.

## Instalar no servidor (Windows)

1. Instale o Python 3 marcando **"Add python.exe to PATH"** e **"Install for all users"**.
2. Copie esta pasta para o servidor, por exemplo `C:\consulta-fichas`, e crie o `config.json`.
3. No PowerShell **como administrador**:
   ```
   powershell -ExecutionPolicy Bypass -File C:\consulta-fichas\instalar.ps1
   ```
   O script libera a porta no firewall só para as redes do `config.json`, encerra uma versão
   antiga que esteja rodando, cria a tarefa agendada "Consulta Fichas" (inicia com o Windows e
   reinicia se cair) e testa o site.
4. Nos computadores, crie um favorito para o endereço mostrado no final.

Para **atualizar**, copie os arquivos novos por cima (o `config.json` não muda) e rode o
`instalar.ps1` de novo.
