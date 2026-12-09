import pytest
from django.contrib.auth.models import Group, User
from rest_framework.test import APIClient


@pytest.fixture
def api_client(db):
    """api_client(group=None, username=None) -> oturum acmis APIClient (client.user ile kullanici)."""

    def make(group=None, username=None):
        user = User.objects.create_user(username or f"u_{group or 'uye'}", password="x")
        if group:
            user.groups.add(Group.objects.get_or_create(name=group)[0])
        client = APIClient()
        client.force_authenticate(user)
        client.user = user
        return client

    return make


@pytest.fixture(autouse=True)
def oneri_model_klasoru(settings, tmp_path):
    """Oneri modeli dosyalari testlerde gecici klasore yazilir, ml/artifacts'a dokunulmaz."""
    settings.ONERI_MODEL_KLASORU = tmp_path / "oneri_modelleri"
    return settings.ONERI_MODEL_KLASORU
