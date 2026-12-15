"""Перевірка посилань eval.citations без API."""
from eval.citations import check_answer, vault_index


def test_citation_checker(vault):
    index = vault_index(vault)
    answer = "Токен живе 30 хв [[JWT#Токен доступу]]. Ролі [[Ролі]]. Вигадка [[Немає]] і [[JWT#Немає розділу]]."
    obs = ['<fragment id="1" source="[[JWT#Токен доступу]]">...</fragment>']
    r = check_answer(answer, index, obs)
    assert (r["total"], r["valid"]) == (4, 2)
    assert [link["reason"] for link in r["links"]] == ["", "", "no such note", "no such section"]
    assert r["links"][0]["grounded"] and not r["links"][1]["grounded"]
