"""Busca de personagem no catálogo: nome original e grafia aproximada."""


def _importar(banco, fonte_id, nome, nome_original=None):
    banco.importar_personagens([{
        "fonte_id": fonte_id, "slug": f"b-{fonte_id}", "nome": nome, "serie": "Série Teste",
        "genero": "feminino", "popularidade": 10, "nome_original": nome_original,
    }])


def testar_busca_acha_grafia_aproximada_e_nome_original(banco):
    _importar(banco, 9201, "Shia Hauria")
    _importar(banco, 9202, "Gwendylon Stacy", "Gwen Stacy")
    _importar(banco, 9203, "Outra Pessoa")
    assert [p["nome"] for p in banco.buscar_personagens("Shia Haulia")] == ["Shia Hauria"]
    assert [p["nome"] for p in banco.buscar_personagens("Gwen Stacy")] == ["Gwendylon Stacy"]
    assert [p["nome"] for p in banco.buscar_personagens("Gwendolyn Stacy")] == ["Gwendylon Stacy"]
