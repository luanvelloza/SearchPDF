"""Percorre os fluxos do protótipo clicando e teclando, como uma colega faria.

Uso (no Windows, com o Edge instalado; não entra nos testes do spdf):
    uv run --no-project --with playwright python verificar.py index.html PASTA_DAS_CAPTURAS
"""
import sys, pathlib
from playwright.sync_api import sync_playwright

URL = pathlib.Path(sys.argv[1]).resolve().as_uri()
OUT = pathlib.Path(sys.argv[2])
erros = []

def ok(cond, msg):
    print(("OK   " if cond else "FALHA") + " " + msg)
    if not cond: erros.append(msg)

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge")
    pg = b.new_page(viewport={"width": 1320, "height": 720})
    pg.on("pageerror", lambda e: erros.append("JS: " + str(e)))
    pg.on("console", lambda m: m.type == "error" and erros.append("console: " + m.text))
    pg.goto(URL)
    pg.evaluate("App.estado.cenario.nuvem = true")

    # 1. Extrair sem nada preenchido -> erro no termo, foco nele
    pg.click("#btn-extrair")
    ok(pg.locator("#erro-termo").is_visible(), "termo vazio mostra erro")
    ok(pg.evaluate("document.activeElement.id") == "termo", "foco vai para o termo")

    # 2. Sugestões ao digitar
    pg.keyboard.type("mar")
    ok(pg.locator("#sug-termo [role=option]").count() == 3, "3 sugestões para 'mar'")
    pg.keyboard.press("ArrowDown"); pg.keyboard.press("Enter")
    ok(pg.input_value("#termo") == "Maria José da Silva", "Enter escolhe a sugestão")
    ok(not pg.locator("#erro-termo").count(), "erro some ao corrigir")

    # 3. Pasta pelo histórico; pasta indisponível não é escolhida
    pg.click("#btn-ultimas-pastas")
    ok(pg.locator("#sug-pasta .indisponivel").count() == 1, "pasta que não existe aparece indisponível")
    pg.click("#sug-pasta [role=option] >> nth=0")
    ok(pg.input_value("#pasta") == "D:\\RH\\2026", "pasta escolhida do histórico")

    # 3b. Ajuda do OCR: abre no clique, fecha com Esc
    pg.click("#ajuda-ocr")
    ok(pg.locator("#balao-ocr").is_visible(), "ajuda do OCR abre")
    pg.keyboard.press("Escape")
    ok(pg.locator("#balao-ocr").count() == 0 and pg.evaluate("document.activeElement.id") == "ajuda-ocr", "Esc fecha a ajuda e volta ao ?")

    # 4. Mais opções: exata desliga a aproximada; ajuda de comparar fecha ao clicar fora
    pg.click("#btn-mais")
    pg.click("#ajuda-comparar")
    ok(pg.locator("#balao-comparar").is_visible(), "ajuda de Como comparar abre")
    pg.click("h1")
    ok(pg.locator("#balao-comparar").count() == 0, "clicar fora fecha a ajuda")
    pg.check("#aproximada")
    pg.click("#modo-exata")
    ok(pg.locator("#aproximada").is_disabled(), "aproximada desligada com busca exata")
    pg.click("#modo-tolerante")
    ok(pg.locator("#aproximada").is_enabled(), "aproximada volta com tolerante")
    pg.fill("#limiar", "150")
    pg.click("#ocr")
    pg.click("#btn-extrair")
    ok(pg.locator("#erro-limiar").is_visible(), "limiar 150 é recusado")
    pg.fill("#limiar", "85")
    pg.click("#btn-mais")
    ok("1 alterada" in pg.inner_text("#btn-mais >> xpath=.."), "Mais opções fechado avisa as alteradas")

    # 5. Extrair: pergunta da nuvem, Esc = não baixar
    pg.click("#btn-extrair")
    pg.wait_for_selector("text=estão só na nuvem", timeout=5000)
    pg.screenshot(path=str(OUT / "f-nuvem.png"))
    pg.keyboard.press("Escape")
    pg.wait_for_selector("text=Lendo com OCR agora", timeout=8000)
    pg.screenshot(path=str(OUT / "f-andamento.png"))
    # parar com Esc
    pg.keyboard.press("Escape")
    ok(pg.locator("text=Parando…").count() > 0, "Esc mostra Parando…")
    pg.wait_for_selector("h1:has-text(\"Execução interrompida\")", timeout=5000)
    ok(pg.locator("text=só na nuvem (não baixado)").count() > 0 or pg.locator("text=ver todos").count() > 0, "não baixados aparecem no resumo")
    pg.screenshot(path=str(OUT / "f-interrompida.png"))

    # 6. Nova busca mantém os campos; revisar antes
    pg.click("#btn-nova")
    ok(pg.input_value("#termo") == "Maria José da Silva", "nova busca mantém o termo")
    pg.click("#btn-revisar")
    pg.wait_for_selector("text=estão só na nuvem", timeout=5000)
    pg.keyboard.press("Enter")
    pg.wait_for_selector("#lista-tabela", timeout=20000)
    total = pg.locator("#lista-tabela tbody tr").count()
    ok(total > 0, f"lista com {total} páginas")
    pg.keyboard.press("ArrowDown"); pg.keyboard.press("ArrowDown")
    pg.keyboard.press("Space")
    ok("1 de" not in pg.inner_text(".contagem") and str(total - 1) + " de" in pg.inner_text(".contagem"), "espaço desmarca: " + pg.inner_text(".contagem"))

    # 6b. Zoom da prévia e página ampliada
    def termo_visivel(caixa):
        return pg.evaluate('''(sel) => { const c = document.querySelector(sel).getBoundingClientRect();
            const m = document.querySelector(sel + " mark").getBoundingClientRect();
            return m.top >= c.top && m.bottom <= c.bottom && m.left >= c.left - 1 && m.right <= c.right + 1; }''', caixa)
    zoom = lambda v: int(pg.inner_text(f'.zoom-valor[data-vista="{v}"]').rstrip("%"))
    ok(pg.locator("#previa-zoom-ajustar[aria-pressed=true]").count() == 1, f"prévia abre ajustada à largura ({zoom('previa')}%)")
    ok(termo_visivel("#vista-previa"), "termo destacado visível na prévia")
    antes = zoom("previa")
    pg.click("#previa-zoom-mais"); pg.click("#previa-zoom-mais")
    ok(zoom("previa") > antes and pg.locator("#previa-zoom-ajustar[aria-pressed=false]").count() == 1, f"+ aumenta o zoom da prévia ({antes}% -> {zoom('previa')}%)")
    ok(pg.locator("#vista-previa.pode-arrastar").count() == 1, "página maior que a prévia pode ser arrastada")
    pg.focus("#vista-previa"); pg.keyboard.press("0")
    ok(zoom("previa") == antes, "tecla 0 volta a ajustar à largura")
    pg.focus("#lista-tabela"); pg.keyboard.press("Enter")
    ok(pg.locator(".visualizador").is_visible() and pg.evaluate("document.activeElement.id") == "vista-ampliada", "Enter abre a página ampliada com o foco nela")
    ok(pg.evaluate("document.querySelector('.app-tela').inert"), "lista atrás fica inacessível")
    ok(termo_visivel("#vista-ampliada"), f"página ampliada centrada no termo ({zoom('ampliada')}%)")
    pg.screenshot(path=str(OUT / "f-ampliada.png"))
    pos = pg.inner_text(".vis-posicao")
    pg.keyboard.press("ArrowRight")
    ok(pg.inner_text(".vis-posicao") != pos and pg.evaluate("document.activeElement.id") == "vista-ampliada", f"seta para a direita passa de página ({pos} -> {pg.inner_text('.vis-posicao')})")
    a = zoom("ampliada"); pg.keyboard.press("+")
    ok(zoom("ampliada") > a, f"+ aumenta o zoom da ampliada ({a}% -> {zoom('ampliada')}%)")
    caixa = pg.locator("#vista-ampliada").bounding_box()
    pg.mouse.move(caixa["x"] + 300, caixa["y"] + 200)
    a = zoom("ampliada"); pg.keyboard.down("Control"); pg.mouse.wheel(0, -100); pg.keyboard.up("Control")
    ok(zoom("ampliada") > a, f"Ctrl+roda aumenta o zoom ({a}% -> {zoom('ampliada')}%)")
    xy = pg.evaluate("[document.querySelector('#vista-ampliada').scrollLeft, document.querySelector('#vista-ampliada').scrollTop]")
    pg.mouse.down(); pg.mouse.move(caixa["x"] + 200, caixa["y"] + 120, steps=5); pg.mouse.up()
    xy2 = pg.evaluate("[document.querySelector('#vista-ampliada').scrollLeft, document.querySelector('#vista-ampliada').scrollTop]")
    ok(xy2[0] > xy[0] and xy2[1] > xy[1], f"arrastar move a página ({xy} -> {xy2})")
    c = pg.inner_text(".contagem")
    pg.click("#amp-marcar")
    ok(pg.inner_text(".contagem") != c, "desmarcar na página ampliada vale para a lista")
    pg.click("#amp-marcar")
    pg.keyboard.press("Escape")
    ok(pg.locator(".visualizador").count() == 0 and pg.evaluate("document.activeElement.id") == "lista-tabela", "Esc fecha e volta para a lista")
    pg.click("#btn-ampliar")
    veu = pg.locator(".veu-vista").bounding_box()
    pg.mouse.click(veu["x"] + 8, veu["y"] + veu["height"] / 2)
    ok(pg.locator(".visualizador").count() == 0, "clique fora fecha a página ampliada")
    pg.click("#filtro-aprox")
    pg.click("#btn-desmarcar-aprox")
    pg.click("#filtro-todas")
    marcadas = pg.inner_text(".contagem")
    pg.screenshot(path=str(OUT / "f-lista-desmarcada.png"))
    # salvar lista com nome repetido
    pg.click("#btn-salvar-lista")
    pg.fill("#nome-lista", "revisao_maria.csv")
    pg.click("text=Salvar >> nth=-1")
    ok(pg.locator("#erro-nome-lista").is_visible(), "não grava por cima de lista existente")
    pg.fill("#nome-lista", "lista_nova")
    pg.click("#dialogo-b1")
    ok(pg.locator(".mensagem-rapida").count() == 1, "lista salva avisa")
    # extrair as marcadas
    pg.click("#btn-extrair-marcadas")
    pg.wait_for_selector("text=páginas extraídas", timeout=20000)
    ok(pg.locator("text=desmarcadas ficaram de fora").count() > 0, "resumo diz quantas ficaram de fora (" + marcadas + ")")
    pg.screenshot(path=str(OUT / "f-resumo-marcadas.png"))

    # 7. Ver páginas (só visualização) e voltar
    pg.click("#btn-ver-todas")
    ok(pg.locator("#lista-tabela input[type=checkbox]").count() == 0, "modo ver não tem caixas de marcar")
    pg.click("#btn-voltar-resumo")
    ok(pg.locator("#btn-abrir-pasta").count() == 1, "voltou ao resumo")

    # 8. Preferências: tema, dpi inválido, workers, voltar ao padrão
    pg.click("#aba-preferencias")
    ok("terminal" not in pg.inner_text(".tela-corpo"), "preferências não falam do terminal")
    pg.click("#tema-escuro")
    ok(pg.evaluate("document.documentElement.dataset.tema") == "escuro", "tema escuro aplicado na hora")
    pg.click("#padrao-tema")
    ok(pg.locator("#tema-sistema[aria-pressed=true]").count() == 1, "tema volta ao padrão (como o Windows)")
    pg.fill("#pref-dpi", "900"); pg.keyboard.press("Tab")
    ok(pg.locator("#erro-pref-dpi").is_visible(), "dpi 900 recusado")
    pg.select_option("#pref-workers", "2")
    ok(pg.locator("#padrao-workers").count() == 1, "workers alterado mostra voltar ao padrão")
    pg.click("#padrao-workers")
    ok(pg.locator("#padrao-workers").count() == 0, "workers voltou ao padrão")
    pg.click("#pref-ocr")
    pg.screenshot(path=str(OUT / "f-preferencias.png"))

    # 9. Páginas escaneadas: preparar e parar, continuar
    pg.click("#aba-escaneadas")
    pg.wait_for_selector("#btn-preparar", timeout=5000)
    pg.click("#btn-preparar")
    pg.wait_for_selector("text=Preparando", timeout=3000)
    pg.wait_for_timeout(1500)
    pg.keyboard.press("Escape")
    pg.wait_for_selector("text=Continuar preparando", timeout=5000)
    pg.click("#btn-preparar")
    pg.wait_for_selector("text=Pasta pronta", timeout=30000)
    ok(True, "pasta preparada")
    pg.screenshot(path=str(OUT / "f-pasta-pronta.png"))

    # 10. Fechar a janela durante a busca
    pg.click("#aba-procurar")
    if pg.locator("#btn-nova").count(): pg.click("#btn-nova")
    pg.evaluate("App.estado.cenario.nuvem = false")
    pg.click("#btn-extrair")
    pg.wait_for_timeout(600)
    pg.click(".barra-titulo .fechar")
    ok(pg.locator("text=Uma busca está em andamento").count() == 1, "fechar no meio pergunta")
    pg.keyboard.press("Enter")
    ok(pg.locator("text=Uma busca está em andamento").count() == 0, "Enter = continuar a busca")
    pg.click(".barra-titulo .fechar")
    pg.click("text=Parar e fechar")
    ok(pg.locator("text=foi fechada").count() == 1, "janela fechada")
    pg.click("#reabrir")

    # 11. Erro inesperado
    pg.evaluate("App.estado.cenario.erro = true")
    pg.click("#btn-extrair")
    pg.wait_for_selector("h2:has-text('erro inesperado')", timeout=15000)
    pg.screenshot(path=str(OUT / "f-erro.png"))
    pg.click("text=Fechar >> nth=-1")
    ok(pg.locator("#btn-extrair").count() == 1, "depois do erro volta à tela principal")

    # 12. Lista do Excel pelo link
    pg.evaluate("App.estado.cenario.erro = false")
    pg.click("#btn-abrir-lista")
    pg.click("#dialogo-b1")
    pg.wait_for_selector("text=não serão usadas", timeout=10000)
    ok(True, "lista do Excel conferida ao abrir, aviso antes de extrair")

    b.close()

print()
print("ERROS:" if erros else "Sem erros.")
for e in erros: print(" -", e)
