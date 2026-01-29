from vpython import *
import random
import time

scene.title = "3D Hospital Simulation — App Users vs Non-Users\n"
scene.width = 1000
scene.height = 600
scene.background = color.gray(0.9)
scene.forward = vector(-1, -0.3, -1)

# -------------------------
# PARAMETERS (edit these)
# -------------------------
NUM_PATIENTS = 30
APP_USER_PROB = 0.5            # probability each patient uses the app
ERROR_RATE_NO_APP = 0.25
ERROR_RATE_WITH_APP = 0.05
EMERGENCY_BASE_PROB = 0.12     # baseline emergency probability
APP_EMERGENCY_BOOST = 0.05     # app flags emergencies earlier => higher detection (simulate)
INTAKE_TIME_NO_APP = (5.0, 8.0)   # seconds (min,max)
INTAKE_TIME_WITH_APP = (2.0, 4.0)
DIAGNOSIS_TIME = (3.0, 6.0)
WALK_SPEED = 1.2               # units / second
SIM_SPEED = 5.0                # multiplier of wall-clock speed
# -------------------------

# Utility: place HUD labels in a corner using label objects
hud = {}
hud['processed'] = label(pos=vector(-8,6,0), text='Processed: 0', box=False, height=12, color=color.black, xoffset=0)
hud['correct'] = label(pos=vector(-8,5.4,0), text='Correct diagnoses: 0', box=False, height=12, color=color.black)
hud['errors'] = label(pos=vector(-8,4.8,0), text='Input errors: 0', box=False, height=12, color=color.black)
hud['in_er'] = label(pos=vector(-8,4.2,0), text='In ER: 0', box=False, height=12, color=color.black)
hud['time'] = label(pos=vector(-8,3.6,0), text='Elapsed: 0s', box=False, height=12, color=color.black)

# Scene objects: floor, reception, waiting chairs, doctor room, ER bay
floor = box(pos=vector(0, -0.51, 0), size=vector(22, 0.5, 14), color=color.white)

# Reception desk
reception = box(pos=vector(-6, 0.2, 4), size=vector(6, 0.8, 1.6), color=color.orange)
reception_label = label(pos=reception.pos + vector(0, 1.0, 0), text='Reception', box=False, height=14)

# Waiting area (rows of low benches)
for i in range(3):
    bench = box(pos=vector(-7 + i*2.8, 0.05, 7.0), size=vector(2.2, 0.2, 0.6), color=color.gray(0.6))

# Doctor room (glass door)
doctor_room = box(pos=vector(4, 0.2, 2.5), size=vector(4, 1.6, 3.6), color=color.cyan, opacity=0.2)
doctor_label = label(pos=doctor_room.pos + vector(0, 1.2, 0), text='Doctor', box=False, height=14)

# ER bay (red area)
er_bay = box(pos=vector(6.5, 0.01, -5.0), size=vector(4, 0.1, 4), color=color.red, opacity=0.25)
er_label = label(pos=er_bay.pos + vector(0, 1.0, 0), text='ER', box=False, height=14)

# Path points:
entrance_point = vector(-11, 0, 0)
reception_point = reception.pos + vector(-1.5, 0, 0)
wait_point = vector(-4, 0, 6)
doctor_point = doctor_room.pos + vector(-1.2, 0, 0)
er_point = er_bay.pos + vector(0, 0, 0)
exit_point = vector(12, 0, 0)  # New exit location

# Stats
stats = {
    'processed': 0,
    'correct': 0,
    'errors': 0,
    'in_er': 0
}

# Queues and occupancy tracking
er_queue = []
doctor_queue = []
current_in_er = None
current_in_doctor = None

class Patient:
    def __init__(self, idx):
        self.idx = idx
        self.uses_app = random.random() < APP_USER_PROB
        self.emergency = random.random() < EMERGENCY_BASE_PROB
        # app users have higher chance to be detected as emergency early
        if not self.emergency and self.uses_app and random.random() < APP_EMERGENCY_BOOST:
            # app may surface a possible emergency that wouldn't be caught otherwise
            self.emergency = True

        # visual representation: base + head
        body_col = color.green if self.uses_app else color.blue
        self.body = cylinder(pos=entrance_point + vector(0, 0.3, 0) + vector(0, 0, -0.6*idx),
                             axis=vector(0, 0.8, 0), radius=0.25, color=body_col)
        self.head = sphere(pos=self.body.pos + vector(0, 1.0, 0), radius=0.22, color=color.white)
        self.label = label(pos=self.head.pos + vector(0, 0.6, 0),
                           text=('App' if self.uses_app else 'NoApp'),
                           box=False, height=10, yoffset=20)
        # initial state
        self.state = 'entering'  # entering -> to_reception -> waiting -> queueing -> to_doctor or to_er -> in_doctor or in_er -> exiting -> done_idle
        self.target = reception_point
        self.progress = 0.0
        self.start_time = time.time()
        self.intake_time = random.uniform(*INTAKE_TIME_WITH_APP) if self.uses_app else random.uniform(*INTAKE_TIME_NO_APP)
        self.diagnosis_time = random.uniform(*DIAGNOSIS_TIME)
        # diagnosis correctness depends on app usage and base rates
        self.diagnosis_error_rate = ERROR_RATE_WITH_APP if self.uses_app else ERROR_RATE_NO_APP
        self.diagnosis_correct = None
        self.in_er = False
        self.waiting_in_queue = False  # for queue state
        self.er_enter_time = None
        self.doctor_enter_time = None

    def step(self, dt):
        global current_in_er, current_in_doctor

        if self.state in ('entering', 'to_reception'):
            direction = self.target - self.body.pos
            dist = mag(direction)
            if dist > 0.05:
                step = direction.norm() * WALK_SPEED * dt * SIM_SPEED
                if mag(step) > dist:
                    step = direction
                self.body.pos += step
                self.head.pos += step
                self.label.pos += step
            else:
                if self.state == 'entering':
                    self.state = 'to_reception'
                    self.target = reception_point
                elif self.state == 'to_reception':
                    self.state = 'waiting'
                    self.wait_start = time.time()

        elif self.state == 'waiting':
            if time.time() - self.wait_start >= self.intake_time:
                if random.random() < (ERROR_RATE_WITH_APP if self.uses_app else ERROR_RATE_NO_APP):
                    stats['errors'] += 1
                if self.emergency:
                    er_queue.append(self)
                    self.waiting_in_queue = True
                    self.state = 'waiting_in_er_queue'
                else:
                    doctor_queue.append(self)
                    self.waiting_in_queue = True
                    self.state = 'waiting_in_doctor_queue'

        elif self.state == 'waiting_in_er_queue':
            if er_queue and er_queue[0] == self and current_in_er is None:
                er_queue.pop(0)
                current_in_er = self
                self.waiting_in_queue = False
                self.state = 'to_er'
                self.target = er_point + vector(0, 0, 0.5*random.random())

        elif self.state == 'waiting_in_doctor_queue':
            if doctor_queue and doctor_queue[0] == self and current_in_doctor is None:
                doctor_queue.pop(0)
                current_in_doctor = self
                self.waiting_in_queue = False
                self.state = 'to_doctor'
                self.target = doctor_point + vector(0, 0, 0.5*random.random())

        elif self.state == 'to_er':
            direction = self.target - self.body.pos
            dist = mag(direction)
            if dist > 0.05:
                step = direction.norm() * WALK_SPEED * dt * SIM_SPEED
                if mag(step) > dist:
                    step = direction
                self.body.pos += step
                self.head.pos += step
                self.label.pos += step
            else:
                self.state = 'in_er'
                self.in_er = True
                self.head.color = color.red
                stats['in_er'] += 1
                self.er_enter_time = time.time()

        elif self.state == 'in_er':
            if time.time() - self.er_enter_time >= 6.0:
                stats['processed'] += 1
                corr_prob = 0.80 if self.uses_app else 0.65
                if random.random() < corr_prob:
                    stats['correct'] += 1
                stats['in_er'] -= 1
                self.state = 'exiting'
                self.target = exit_point
                self.in_er = False
                self.head.color = color.white
                current_in_er = None

        elif self.state == 'to_doctor':
            direction = self.target - self.body.pos
            dist = mag(direction)
            if dist > 0.05:
                step = direction.norm() * WALK_SPEED * dt * SIM_SPEED
                if mag(step) > dist:
                    step = direction
                self.body.pos += step
                self.head.pos += step
                self.label.pos += step
            else:
                self.state = 'in_doctor'
                self.doctor_enter_time = time.time()

        elif self.state == 'in_doctor':
            if time.time() - self.doctor_enter_time >= self.diagnosis_time:
                self.diagnosis_correct = random.random() >= self.diagnosis_error_rate
                stats['processed'] += 1
                if self.diagnosis_correct:
                    stats['correct'] += 1
                self.state = 'exiting'
                self.target = exit_point
                current_in_doctor = None

        elif self.state == 'exiting':
            direction = self.target - self.body.pos
            dist = mag(direction)
            if dist > 0.05:
                step = direction.norm() * WALK_SPEED * dt * SIM_SPEED
                if mag(step) > dist:
                    step = direction
                self.body.pos += step
                self.head.pos += step
                self.label.pos += step
            else:
                self.body.opacity = 0.3
                self.head.opacity = 0.3
                self.label.visible = False
                self.state = 'done_idle'

# Initialize patients
patients = []
for i in range(NUM_PATIENTS):
    p = Patient(i)
    p.body.pos += vector(0, 0, 0.6*i)
    p.head.pos = p.body.pos + vector(0, 1.0, 0)
    p.label.pos = p.head.pos + vector(0, 0.6, 0)
    p.state = 'entering'
    patients.append(p)

# Timer
start_time = time.time()
last_update = start_time

# Main loop
while True:
    rate(60)  # limit to 60 fps
    now = time.time()
    dt = now - last_update
    last_update = now

    for p in patients:
        if p.state not in ('done', 'done_idle'):
            p.step(dt)

    if now - start_time < 0.001 or int((now - start_time) * 10) % 3 == 0:
        elapsed = int(now - start_time)
        hud['processed'].text = f'Processed: {stats["processed"]}'
        hud['correct'].text = f'Correct diagnoses: {stats["correct"]}'
        hud['errors'].text = f'Input errors: {stats["errors"]}'
        hud['in_er'].text = f'In ER: {stats["in_er"]}'
        hud['time'].text = f'Elapsed: {elapsed}s'

    all_done = all(p.state in ('done_idle', 'done') for p in patients)
    if all_done:
        hud['time'].text += "  — Simulation finished"
        break

# Final summary printed to console
print("Simulation finished.")
print(f"Processed: {stats['processed']}")
print(f"Correct diagnoses: {stats['correct']}")
print(f"Input errors: {stats['errors']}")
print(f"In ER at end: {stats['in_er']}")
