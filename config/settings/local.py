"""Local development settings; process variables take precedence over .env."""

import os

from .base import *

DEBUG = os.getenv("DEBUG", "True").lower() in ("true", "1", "yes")
