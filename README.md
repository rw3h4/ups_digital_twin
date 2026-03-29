# UPS Digital Twin: Architecture & System Breakdown - Web-Based Simulation
A real-time **Uninterruptible Power Supply (UPS) digital twin** built with Python and Flask, featuring alive web dashboard for visualization, control and fault simulation.

This project models a **100KVA, 3-Phase Online Double-Conversion UPS** operating under East African grid conditions (415/240VAC, 50Hz) and is designed as a foundation for 

- Microgrid Simulation
- SCADA/EMS prototyping
- Power Systems Education
- Digital Twin Research 

## Features

### Real-Time Simulation
- Continous UPS Simulation loop (background thread)
- Adjustable simulation speed
- Live system state updates via REST API

### Interactive Dashboard 
- Web-based UI
- Real-time metrics 
    - Input/Output power
    - Load percentage 
    - Battery State of Charge (SOC)
- Event log display

<img width="1581" height="660" alt="Pasted image" src="https://github.com/user-attachments/assets/63ae7989-41dd-4dc9-89e2-d9c53e6fb9d7" />

### Control Interface 
- Load adjustment (0-100%)
- UPS mode control
- Pause/Resume simulation 
- Speed scaling (x1, x2, x5)

### Fault Injection 
Simulate realistic grid conditions:
- Voltage Sag 
- Voltage Surge 
- Total Outage

  <img width="1597" height="564" alt="Pasted image (2)" src="https://github.com/user-attachments/assets/1dae0e70-dc0c-4847-911d-c82bc88069bf" />



