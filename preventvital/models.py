"""
Every table of the application in one metadata object (audit package 6).

Only what needs the complete schema imports this module: migrations, tests and the start of the application. Feature
packages import `core.models` and each other's models directly, so that nothing depends on this list.
"""
from .assurance import models as _assurance_models  # noqa: F401
from .cardio import models as _cardio_models  # noqa: F401
from .chatmemory import models as _chat_models  # noqa: F401
from .clinical import models as _clinical_models  # noqa: F401
from .core.models import *  # noqa: F401,F403
from .core.models import Base  # noqa: F401
from .dataquality import models as _dq_models  # noqa: F401
from .experience import models as _experience_models  # noqa: F401
from .health import models as _health_models  # noqa: F401
from .interpretation import models as _interpretation_models  # noqa: F401
from .knowledge import models as _knowledge_models  # noqa: F401
from .labs import models as _lab_models  # noqa: F401
from .pilot import models as _pilot_models  # noqa: F401
from .programs import models as _program_models  # noqa: F401
from .risk import models as _risk_models  # noqa: F401
from .score import models as _score_models  # noqa: F401
from .vita import models as _vita_models  # noqa: F401
