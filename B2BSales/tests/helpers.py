"""Utilitários compartilhados pelos testes de configuração do projeto."""
import importlib.util
import os
from pathlib import Path
from unittest import mock

SETTINGS_PATH = Path(__file__).resolve().parent.parent / "settings.py"


def carregar_settings(env=None):
    """Executa B2BSales/settings.py do zero com variáveis de ambiente controladas.

    Não altera `django.conf.settings`; devolve um módulo isolado, o que permite
    testar como o settings se comporta em produção (DEBUG=0) sem afetar os
    demais testes. O ambiente fica limpo: só `env` é visível durante a execução.
    """
    spec = importlib.util.spec_from_file_location("settings_isolado", SETTINGS_PATH)
    modulo = importlib.util.module_from_spec(spec)
    with mock.patch.dict(os.environ, env or {}, clear=True):
        spec.loader.exec_module(modulo)
    return modulo
