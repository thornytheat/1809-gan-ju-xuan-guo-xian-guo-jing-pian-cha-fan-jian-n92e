import pytest
from citralign.workflow import Session

@pytest.fixture(scope='session')
def session():
    return Session()
