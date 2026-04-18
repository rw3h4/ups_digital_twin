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

class UPSSpecs:
    """
    Specfications for the simulated UPS system
    """
    CAPACITY_KVA = 100.00
    POWER_FACTOR = 1.0
    CAPACITY_KW = CAPACITY_KVA * POWER_FACTOR

    INPUT_PHASES = 3
    OUTPUT_PHASES = 3

    # Modern IGBT rectifier
    RECTIFIER_EFFICIENCY = 0.96

    # PWM-based IGBT inverter 
    INVERTER_EFFICIENCY = 0.94

    # Battery specifications
    BATTERY_VOLTAGE_NOMINAL = 384.0
    BATTERY_VOLTAGE_FULL = 384.0
    BATTERY_VOLTAGE_DISCHARGED = 320.0
    BATTERY_CAPACITY_AH = 200.0
    BATTERY_STRINGS = 1

    # Total Energy stored:
    #   E = V * Ah * strings = 384V * 200Ah * 1 = 76.8 kWh
    # At Full load (100KW)
    #   Discharge_Current = 100,000 / (384V * 0.94) = 277 A
    #   Runtime = (200Ah / 277A) * 60 = 43.3 minutes
    # At 50% load (Half load = 50KW)
    #   Discharge_Current = 50,000 / (384V * 0.94) = 138.5 A
    #   Runtime = (200Ah / 138.5A) * 60 = 86.6 minutes
    OUTPUT_VOLTAGE_REG_PCT = 1.0
    OUTPUT_FREQ_REG_HZ = 0.1

    # Harmonic distortion 
    INPUT_THDI_MAX = 3.0
    OUTPUT_THDV_MAX = 2.0

    # Transfer time 
    TRANSFER_TIME_MS = 0

    TOPOLOGY = "Online Double Conversion"

    BULK_CHARGE_CURRENT = 15.0
    FLOAT_CHARGE_CURRENT = 2.5

class UPSMode(Enum):
    ONLINE =  "ONLINE"
    BATTERY = "BATTERY"
    BYPASS = "BYPASS"
    OFF = "OFF"

class FaultType(Enum):
    # Grid Fault scenarios
    NONE = "none"
    VOLTAGE_SAG = "sag"
    VOLTAGE_SURGE = "surge"
    TOTAL_OUTAGE = "outage"
    FREQUENCY_DRIFT = "freq_drift"
    HARMONICS = "harmonics"

@dataclass 
class PhaseReading:
    voltage: float = 0.0
    current: float = 0.0
    thd: float = 0.0
    power_factor: float = 1.0

    @property
    def active_power_kw(self) -> float:
        return (self.voltage * self.current * self.power_factor) / 1000.0
    
    @property
    def apparent_power_kva(self) -> float:
        return (self.voltage * self.current) / 1000.0
    
    @property
    def reactive_power_kvar(self) -> float:
        s = self.apparent_power_kva
        p = self.active_power_kw
        q_squared = s * s - p * p 
        return math.sqrt(max(0, q_squared))
    
@dataclass
class BatteryState:
    soc: float = 95.0
    voltage: float = 384.0
    current: float = 2.5
    temperature: float = 25.0

    @property
    def energy_stored_kwh(self) -> float:
        """Remaining energy = V x Ah x SOC/100 / 1000"""
        return self.voltage * UPSSpecs.BATTERY_CAPACITY_AH * (self.soc / 100.0) / 1000.0
    
    @property
    def is_charging(self) -> bool:
        return self.current > 0.1
    
    @property
    def is_discharging(self) -> bool:
        return self.current < -0.1
    
@dataclass
class UPSState:
    """
    Snapshot of the UPS system state at a given time
    """
    timestamp: float = 0.0
    tick: int = 0

    # Operating Mode 
    mode: UPSMode = UPSMode.ONLINE

    # Input 
    input_phases: List[PhaseReading] = field(
        default_factory=lambda: [PhaseReading(240.0, 0.0, 2.5), 
                                 PhaseReading(240.0, 0.0, 2.5), 
                                 PhaseReading(240.0, 0, 2.5)]
    )
    input_frequency: float = 50.0

    # Output
    output_phases: List[PhaseReading] = field(
        default_factory=lambda: [PhaseReading(240.0, 0.0, 1.5), 
                                 PhaseReading(240.0, 0.0, 1.5), 
                                 PhaseReading(240.0, 0.0, 1.5)]
    )
    output_frequency: float = 50.0

    # Battery 
    battery: BatteryState = field(default_factory=BatteryState)

    # System
    load_pct: float = 60.0
    efficiency: float = 90.0
    temperature: float =  28.0
    runtime_minutes: float = 999.0

    # Fault status
    active_fault: FaultType = FaultType.NONE
    fault_active: bool = False

    # Derived totals
    @property
    def total_input_power_kw(self) -> float:
        return sum(p.active_power_kw for p in self.input_phases)
    
    @property
    def total_output_power_kw(self) -> float:
        return sum(p.active_power_kw for p in self.output_phases)
    
    @property
    def total_input_power_kva(self) -> float:
        return sum(p.apparent_power_kva for p in self.input_phases)
    
    @property
    def total_output_power_kva(self) -> float:
        return sum(p.apparent_power_kva for p in self.output_phases)
    

class UPSSimulator:
    """
    The simulation engine. Call step() to advance time repeatedly 
    """
    def __init__(self):
        self.state = UPSState()
        self.events: List[Dict[str, str]] = []
        self.lock = threading.Lock()

        self.sim_speed = 1 
        self.running = True
        self.tick_interval = 0.5 

        self._grid_stable_ticks = 0
        self._grid_return_threshold = 10


    def _gaussian(self, mean: float, std: float) -> float:
        """
        Generate a random value from a normal/gaussian distribution
        """
        return random.gauss(mean, std)
        
    def _clamp(self, value: float, lo: float, hi: float) -> float:
        """Keep a value within specified bounds"""
        return max(lo, min(hi, value))
        
    def _simulate_grid_input(self) -> tuple:
        """
        Generate grid voltage for this tick
        """
        norm_v = Grid.NOMINAL_VOLTAGE_LN
        norm_f = Grid.FREQUENCY

        v_noise = self._gaussian(0, 3.0)
        f_noise = self._gaussian(0, 0.15)
        thd = max(0.5, self._gaussian(2.5, 0.5))

        if self.state.fault_active:
            fault = self.state.active_fault

            if fault == FaultType.VOLTAGE_SAG:
                v_noise -= 40

            elif fault == FaultType.VOLTAGE_SURGE:
                v_noise += 35

            elif fault == FaultType.TOTAL_OUTAGE:
                return ([0.0, 0.0, 0.0], 0.0, 0.0)
                
            elif fault == FaultType.FREQUENCY_DRIFT:
                f_noise += 3.5

            elif fault == FaultType.HARMONICS:
                thd = self._gaussian(15.0, 2.0)

        voltages = [
            self._clamp(norm_v + v_noise + self._gaussian(0, 1.5), 0, 300)
            for _ in range(3)
        ]

        frequency = self._clamp(norm_f + f_noise, 0, 60)

        return (voltages, frequency, max(0, thd))
        
    def _evaluate_mode(self, grid_voltages: List[float], grid_freq: float) -> UPSMode:
        """
        Determine the UPS operating mode based on grid conditions.

        This is the brain of the UPS. In real hardware this logic 
        runs on a DSP that samples the grid 10,000+ times per sec 
        """
        current_mode = self.state.mode

        if current_mode in (UPSMode.OFF, UPSMode.BYPASS):
            return current_mode
        grid_voltage_ok = all(
            Grid.VOLTAGE_LN_MIN < v < Grid.VOLTAGE_LN_MAX
            for v in grid_voltages
        )
        grid_freq_ok = Grid.FREQ_MIN < grid_freq < Grid.FREQ_MAX
        grid_ok = grid_voltage_ok and grid_freq_ok

        if current_mode == UPSMode.ONLINE:
            if not grid_ok:
                # Grid failed, transfer to battery immediately
                self._grid_stable_ticks = 0
                reason = []
                if not grid_voltage_ok:
                    avg_v = sum(grid_voltages) / 3
                    reason.append(f"voltage={avg_v:.1f}V")
                if not grid_freq_ok:
                    reason.append(f"freq={grid_freq:.2f}Hz")
                fault_name = self.state.active_fault.value if self.state.fault_active else "grid anomaly"
                self._add_event("ALARM", f"Grid failure ({', '.join(reason)}) - transferring to battery [{fault_name}]")
                return UPSMode.BATTERY
        elif current_mode == UPSMode.BATTERY:
            if grid_ok:
                # Grid seems to be back, but wait for stability
                self._grid_stable_ticks += 1
                if self._grid_stable_ticks >= self._grid_return_threshold:
                    self._add_event("INFO", "Grid stable, returning to online mode")
                    self._grid_stable_ticks = 0
                    return UPSMode.ONLINE
            else:
                # Grid still bad, reset stability counter 
                self._grid_stable_ticks = 0

            if self.state.battery.soc <= 0:
                self._add_event("ALARM", "Battery depleted, UPS shutting down")
                return UPSMode.OFF 
        return current_mode

    def _calculate_rectifier(self, grid_voltages: List[float], load_kw: float) -> List[float]:
        if self.state.mode == UPSMode.OFF:
            return [0.0, 0.0, 0.0]

        # In BYPASS, input power = output power (approximately)
        if self.state.mode == UPSMode.BYPASS:
            input_pf = UPSSpecs.POWER_FACTOR
            p_needed = load_kw 
        else:
            # Total power rectifier must pull from the grid 
            p_needed = load_kw / UPSSpecs.INVERTER_EFFICIENCY / UPSSpecs.RECTIFIER_EFFICIENCY
            input_pf = 0.99

            # Add battery charging power if battery is not full
            if self.state.battery.soc < 100:
                charge_current = (UPSSpecs.BULK_CHARGE_CURRENT
                                    if self.state.battery.soc < 90
                                    else UPSSpecs.FLOAT_CHARGE_CURRENT)
                p_charge = (charge_current * self.state.battery.voltage) / 1000.0
                p_needed += p_charge

        # Per phase current (assuming balanced load across three phases)
        currents = []
        for i in range(3):
            if grid_voltages[i] > 10:
                i_phase = (p_needed * 1000) / (3 * grid_voltages[i] * input_pf)
                i_phase += self._gaussian(0, 0.3)
                currents.append(max(0, i_phase))
            else:
                currents.append(0.0)
        return currents 

    def _update_battery(self, load_kw: float, dt_seconds: float) -> BatteryState:
        """
        Update battery state based on the current operating mode
        """
        batt = BatteryState(
            soc=self.state.battery.soc,
            voltage=self.state.battery.voltage,
            current=self.state.battery.current,
            temperature=self.state.battery.temperature,
        )

        # Scale dt by simulation speed
        effective_dt = dt_seconds * self.sim_speed

        if self.state.mode == UPSMode.BATTERY:
            # Discharging 
            if batt.voltage > 0:
                discharge_current = (load_kw * 1000) / (batt.voltage * UPSSpecs.INVERTER_EFFICIENCY)
            else:
                discharge_current = 0 

            batt.current = -discharge_current # Negative implies discharging 

            # SOC decrease
            delta_soc = (discharge_current * effective_dt) / (UPSSpecs.BATTERY_CAPACITY_AH * 3600) * 100 
            batt.soc = self._clamp(batt.soc - delta_soc, 0, 100)

            # Voltage drops with SOC 
            batt.voltage = (UPSSpecs.BATTERY_VOLTAGE_DISCHARGED + (batt.soc / 100) * (UPSSpecs.BATTERY_VOLTAGE_FULL - UPSSpecs.BATTERY_VOLTAGE_DISCHARGED))

            # Battery heats up when discharging
            batt.temperature += 0.001 * discharge_current * effective_dt

            # Low SOC warnings 
            if batt.soc < 10 and self.state.battery.soc >= 10:
                self._add_event("ALARM", f"Battery critically low - {batt.soc:.1f}% SOC")
            elif batt.soc < 25 and self.state.battery.soc >= 25:
                self._add_event("WARN", f"Battery Low - {batt.soc:.1f}% SOC")
        elif self.state.mode == UPSMode.ONLINE:
            if batt.soc < 100:
                charge_current = (UPSSpecs.BULK_CHARGE_CURRENT
                                    if batt.soc < 90
                                    else UPSSpecs.FLOAT_CHARGE_CURRENT)
                batt.current = charge_current

                delta_soc = (charge_current * effective_dt) / (UPSSpecs.BATTERY_CAPACITY_AH * 3600) * 100
                batt.soc = self._clamp(batt.soc + delta_soc, 0, 100)

            else:
                batt.current = UPSSpecs.FLOAT_CHARGE_CURRENT
                batt.soc = 100.0

            batt.voltage = (UPSSpecs.BATTERY_VOLTAGE_DISCHARGED + (batt.soc / 100) * (UPSSpecs.BATTERY_VOLTAGE_FULL - UPSSpecs.BATTERY_VOLTAGE_DISCHARGED))

            # Cool down towards ambient
            batt.temperature = batt.temperature + 0.01 * (25.0 - batt.temperature) * effective_dt
        else:
            # OFF or BYPASS: battery idle
            batt.current = 0.0
            batt.temperature = batt.temperature + 0.01 * (25.0 - batt.temperature) * effective_dt

        return batt 
        
    def _calculate_inverter(self, load_kw: float) -> tuple:
        """
        Calculate the UPS output or what the load/data center actually sees
        """
        mode = self.state.mode

        if mode == UPSMode.OFF:
            phases = [PhaseReading(0, 0, 0) for _ in range(3)]
            return (phases, 0.0)
            
        if mode == UPSMode.BYPASS:
            # Output = Input and no conditioning 
            phases = [
                PhaseReading(
                    voltage=self.state.input_phases[i].voltage,
                    current=(load_kw * 1000) / (3 * max(1, self.state.input_phases[i].voltage)),
                    thd=self.state.input_phases[i].thd,
                    power_factor=UPSSpecs.POWER_FACTOR,
                    )
                    for i in range(3)  
            ]

            return (phases, self.state.input_frequency)
            
        # ONLINE or BATTERY: The inverter produces clean output
        out_voltage = 240.0 + self._gaussian(0, 0.3)
        out_freq = 50.0 + self._gaussian(0, 0.02)
        out_thd = max(0.5, self._gaussian(1.5, 0.3))

        per_phase_current = (load_kw * 1000) / (3 * out_voltage * UPSSpecs.POWER_FACTOR)

        phases = [
            PhaseReading(
                voltage=self._clamp(out_voltage + self._gaussian(0, 0.2), 235, 245),
                current=max(0, per_phase_current + self._gaussian(0, 0.2)),
                thd=self._clamp(out_thd + self._gaussian(0, 0.1), 0.5, 5),
                power_factor=UPSSpecs.POWER_FACTOR,
            )
            for _ in range(3)
        ]

        return (phases, out_freq)
        
    def _calculate_efficiency(self, load_pct: float) -> float:
        """
        UPS efficiency varies with losses:
        Fixed losses:  control electronics, cooling fans, transformer core losses
        typically  2-4kw for a 100kva unit
        Proportional losses: IsqR heating in semiconductors copper losses.
        These scale with load

        For Battery mode only inverter efficiency matters (no rectifier)
        For Bypass mode, efficiency is ~99% (only cable losses)
        """
        mode = self.state.mode
        load_fraction = load_pct / 100.0

        if mode == UPSMode.OFF:
            return 0.0
        elif mode == UPSMode.BYPASS:
            return 99.0
        elif mode == UPSMode.BATTERY:
            base = UPSSpecs.INVERTER_EFFICIENCY
            return base * (0.85 + 0.15 * load_fraction) * 100
        else:
            base = UPSSpecs.RECTIFIER_EFFICIENCY * UPSSpecs.INVERTER_EFFICIENCY
            return base * (0.85 + 0.15 * load_fraction) * 100
            

    def _estimate_runtime(self, load_kw: float) -> float:
        """
        Estimate remaining battery run time in minutes
        """
        if load_kw <= 0:
            return 9999.0
            
        energy_wh = (self.state.battery.voltage *
                        UPSSpecs.BATTERY_CAPACITY_AH *
                        (self.state.battery.soc / 100.0))
        power_draw_w = (load_kw * 1000) / UPSSpecs.INVERTER_EFFICIENCY

        if power_draw_w <= 0:
            return 9999.0
            
        runtime_hrs = energy_wh / power_draw_w
        return runtime_hrs * 60
        
    def _add_event(self, level: str, msg: str):
        """
        Add an event to the log (thread-safe)
        """
        event = {
            "time": time.strftime("%H:%M:%S"),
            "level": level,
            "msg": msg,
        }
        self.events.append(event)
        # Keep the last 100 events
        if len(self.events) > 100:
            self.events = self.events[-100:]

    def step(self):
        """
        Advance the simulation by one tick 
        Main loop body body and order of operations matters:

        Simulate grid input
            Decide operating mode 
            Calculate rectifier/input currents
            Update battery 
            Calculate inverter/output 
            Calculate system efficiency 
            Estimate runtime
            Update temperature 
            Package results into a snapshot 
        """
        with self.lock:
            dt = self.tick_interval
            load_kw = UPSSpecs.CAPACITY_KW * (self.state.load_pct / 100.0)
        
            grid_voltages, grid_freq, grid_thd = self._simulate_grid_input()
        
            new_mode = self._evaluate_mode(grid_voltages, grid_freq)
            self.state.mode = new_mode
        
            input_currents = self._calculate_rectifier(grid_voltages, load_kw)
        
            # Build input phase readings 
            self.state.input_phases = [
                PhaseReading(
                    voltage=grid_voltages[i],
                    current=input_currents[i] if i < len(input_currents) else 0.0,
                    thd=self._clamp(grid_thd + self._gaussian(0, 0.3), 0, 30),
                    power_factor=0.99 if new_mode == UPSMode.ONLINE else 0.0,
                )
                for i in range(3)
            ]
            self.state.input_frequency = grid_freq
        
            self.state.battery = self._update_battery(load_kw, dt)
            output_phases, output_freq = self._calculate_inverter(load_kw)  # Fixed method name
        
            self.state.output_phases = output_phases
            self.state.output_frequency = output_freq
        
            self.state.efficiency = self._calculate_efficiency(self.state.load_pct)
            self.state.runtime_minutes = self._estimate_runtime(load_kw)
        
            # Simple model: temp rises with load, dissipates towards ambient
            ambient = 28.0
            heat_generation = (1 - self.state.efficiency / 100) * load_kw * 0.5  # Increased coefficient for visible change
            cooling = 0.1 * (self.state.temperature - ambient)
            self.state.temperature = self._clamp(self.state.temperature + (heat_generation - cooling) * dt, 20, 85)
        
            self.state.tick += 1
            self.state.timestamp = time.time()

    def set_load(self, pct: float):
        with self.lock:
            self.state.load_pct = self._clamp(pct, 0, 100)

    def set_faults(self, fault_type: str, active: bool):
        with self.lock:
            try:
                self.state.active_fault = FaultType(fault_type)
            except ValueError:
                self.state.active_fault = FaultType.NONE

            self.state.fault_active = active

            if active and self.state.active_fault != FaultType.NONE:
                self._add_event("ALARM", f"Fault injected: {self.state.active_fault.value}")
            else:
                self._add_event("INFO", "Fault cleared")


    def set_fault(self, fault_type: str, active: bool):
        self.set_faults(fault_type, active)

    def set_mode(self, mode_str: str):
        with self.lock:
            try:
                new_mode = UPSMode(mode_str)
                self.state.mode = new_mode
                self._add_event("INFO", f"Manual mode change -> {mode_str}")
            except ValueError:
                pass 

    def set_sim_speed(self, speed: int):
        with self.lock:
            self.sim_speed = max(1, min(20, speed))

    def get_state_dict(self) -> dict:
        """
        Serialize the current state to a dictionary for the web API
        """
        with self.lock:
            s = self.state
            return {
                "tick": s.tick,
                "mode": s.mode.value,
                "load_pct": round(s.load_pct, 1),
                "efficiency": round(s.efficiency, 1),
                "temperature": round(s.temperature, 1),
                "runtime_minutes": round(s.runtime_minutes, 1),
                "input": {
                    "frequency": round(s.input_frequency, 2),
                    "phases": [
                        {
                            "voltage": round(p.voltage, 1),
                            "current": round(p.current, 1),
                            "thd": round(p.thd, 1),
                            "power_kw": round(p.active_power_kw, 2),
                            "power_kva": round(p.apparent_power_kva, 2),
                            "pf": round(p.power_factor, 2)
                        }
                        for p in s.input_phases
                    ],
                    "total_kw":  round(s.total_input_power_kw, 1),
                    "total_kva": round(s.total_input_power_kva, 1),
                },
                "output": {
                    "frequency": round(s.output_frequency, 2),
                    "phases": [
                        {
                            "voltage": round(p.voltage, 1),
                            "current": round(p.current, 1),
                            "thd": round(p.thd, 1),
                            "power_kw": round(p.active_power_kw, 2), 
                            "power_kva": round(p.apparent_power_kva, 2),
                            "pf": round(p.power_factor, 2)
                        }
                        for p in s.output_phases
                    ],
                    "total_kw": round(s.total_output_power_kw, 1),
                    "total_kva": round(s.total_output_power_kva, 1),
                },
                "battery": {
                    "soc": round(s.battery.soc, 1),
                    "voltage": round(s.battery.voltage),
                    "current": round(s.battery.current, 1),
                    "temperature": round(s.battery.temperature, 1), 
                    "energy_kwh": round(s.battery.energy_stored_kwh, 1),
                    "status": "Charging" if s.battery.is_charging else "Discharging" if s.battery.is_discharging else "Idle"
                }, 
                "fault": {
                    "type": s.active_fault.value,
                    "active": s.fault_active,
                },
                "events": self.events[-20:],
                "sim_speed": self.sim_speed,
            }
