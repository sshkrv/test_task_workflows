import pytest
from pydantic import BaseModel

from app.workflows import base


def test_all_workflows_expose_the_contract():
    workflows = base.list_workflows()
    assert len(workflows) >= 2
    for w in workflows:
        assert w.type_name
        assert w.display_name
        assert issubclass(w.input_schema, BaseModel)


def test_get_unknown_workflow_raises():
    with pytest.raises(KeyError, match="does_not_exist"):
        base.get_workflow("does_not_exist")


def test_duplicate_registration_rejected():
    existing = base.list_workflows()[0]
    with pytest.raises(ValueError, match="Duplicate"):
        base.register(type(existing))
