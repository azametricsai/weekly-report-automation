from datetime import date

import pytest

from weekly_report.sample import write_days


@pytest.fixture(scope="session")
def sample(tmp_path_factory):
    """Four weeks of sample exports, ending Sunday Dec 20, 2026."""
    folder = tmp_path_factory.mktemp("sample")
    write_days(folder, until=date(2026, 12, 20), days=28)
    return folder
