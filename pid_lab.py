from engine.pid_engine import SYSTEM_PRESETS, auto_tune, simulate_closed_loop, compute_performance_metrics


def run_pid_lab(category_key: str, tau: float = 1.0) -> dict:
    if category_key not in SYSTEM_PRESETS:
        raise ValueError(f"Unknown system category: {category_key}")
    gains = auto_tune(category_key, tau=tau)
    time, response = simulate_closed_loop(category_key, gains["Kp"], gains["Ki"], gains["Kd"], tau=tau)
    metrics = compute_performance_metrics(time, response)
    return {
        "system_name": SYSTEM_PRESETS[category_key]["name"],
        "gains": gains,
        "metrics": metrics,
        "time": time,
        "response": response,
        "tau": tau,
    }


def format_pid_result_for_llm(result: dict) -> str:
    g = result["gains"]
    m = result["metrics"]
    tau = result.get("tau", 1.0)
    tau_note = (
        "using the default canonical (unscaled) model since no characteristic "
        "time was provided"
        if tau == 1.0 else
        f"time-scaled using the user-provided characteristic response time of {tau:.2f}s"
    )
    return (
        f"System: {result['system_name']} ({tau_note})\n"
        f"Tuning method used: {g['method']}\n"
        f"Calculated gains: Kp={g['Kp']:.3f}, Ki={g['Ki']:.3f}, Kd={g['Kd']:.3f}\n"
        f"Performance: {m['percent_overshoot']}% overshoot, "
        f"{m['settling_time']}s settling time, "
        f"{m['steady_state_error']} steady-state error."
    )


PID_CODE_TEMPLATE = """// Auto-generated PID controller — based on an idealized/canonical system model,
// NOT your specific measured hardware. Treat these gains as a starting point,
// not a final answer — you will likely need to fine-tune them on your real system.
// Verify all pin numbers and sensor/motor logic before uploading.
const int SENSOR_PIN = A0;      // TODO: set to your actual feedback sensor pin
const int MOTOR_PWM_PIN = 9;    // TODO: set to your actual motor driver PWM pin
const int MOTOR_DIR_PIN = 8;    // TODO: set to your actual motor driver direction pin
float Kp = {Kp:.4f};
float Ki = {Ki:.4f};
float Kd = {Kd:.4f};
float integral = 0;
float previous_error = 0;
unsigned long last_time = 0;
float setpoint = 0;   // TODO: set your target value (position/speed/angle, in your sensor's units)
float compute_pid(float setpoint, float measured_value, float dt) {{
    float error = setpoint - measured_value;
    integral += error * dt;
    float derivative = (dt > 0) ? (error - previous_error) / dt : 0;
    previous_error = error;
    return (Kp * error) + (Ki * integral) + (Kd * derivative);
}}
void setup() {{
    Serial.begin(9600);
    pinMode(MOTOR_PWM_PIN, OUTPUT);
    pinMode(MOTOR_DIR_PIN, OUTPUT);
    last_time = millis();
}}
void loop() {{
    unsigned long now = millis();
    float dt = (now - last_time) / 1000.0;
    last_time = now;
    float measured_value = analogRead(SENSOR_PIN);   // TODO: convert raw reading to real units if needed
    float output = compute_pid(setpoint, measured_value, dt);
    if (output >= 0) {{
        digitalWrite(MOTOR_DIR_PIN, HIGH);
    }} else {{
        digitalWrite(MOTOR_DIR_PIN, LOW);
        output = -output;
    }}
    output = constrain(output, 0, 255);
    analogWrite(MOTOR_PWM_PIN, (int)output);
    Serial.print("Error: ");
    Serial.println(setpoint - measured_value);
    delay(10);
}}
"""


def generate_pid_code(gains: dict) -> str:
    return PID_CODE_TEMPLATE.format(Kp=gains["Kp"], Ki=gains["Ki"], Kd=gains["Kd"])
