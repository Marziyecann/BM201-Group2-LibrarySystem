import pytest


@pytest.mark.django_db
def test_api_dokumani_butun_modulleri_icerir(client):
    assert client.get("/api/docs/").status_code == 200
    yanit = client.get("/api/schema/?format=json")
    assert yanit.status_code == 200
    yollar = yanit.json()["paths"]
    moduller = {yol.split("/")[2] for yol in yollar}
    assert moduller >= {
        "kimlik", "katalog", "uyelik", "odunc", "rezervasyon", "ceza",
        "oneri", "yonetim", "rapor", "asistan", "bildirim",
    }
