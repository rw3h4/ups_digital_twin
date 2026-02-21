"""
UPS Digital Twin Core Simulation Model

This module intends to provide the physics and EE calculations 
for simulating a 100KVA Online Double Conversion UPS designed
to be used on the Ugandan grid
"""

import math
import time
import random
import threading 
from dataclasses import dataclass, field 
from typing import List, Optional, Dict, Any
from enum import Enum 

class Grid:
    NOMINAL_VOLTAGE_LL = 415.0
    NOMINAL_VOLTAGE_LN = 240.0
    FREQUENCY =  50.0
    VOLTAGE_TOLERANCE_PCT = 10.0
    FREQ_TOLERANCE_PCT = 5.0

    # Derived Limits
    VOLTAGE_LN_MIN = NOMINAL_VOLTAGE_LN * (1 - VOLTAGE_TOLERANCE_PCT / 100)
    VOLTAGE_LN_MAX = NOMINAL_VOLTAGE_LN * (1 + VOLTAGE_TOLERANCE_PCT / 100)
    FREQ_MIN = FREQUENCY * (1 - FREQ_TOLERANCE_PCT / 100)
    FREQ_MAX = FREQUENCY * (1 + FREQ_TOLERANCE_PCT / 100)