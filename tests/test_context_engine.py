from providers.context_engine import tokens


def test_tokens_basic():
    assert 'mobile' in tokens('melhorar mobile portal aluno')
