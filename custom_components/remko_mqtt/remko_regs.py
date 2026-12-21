"""Remko MQTT registries."""

# Model definitions
WKF = "WKF"
WSP = "WSP"
ALL = {WKF, WSP}

# Group definitions (for Config/Options Flow filtering)
GROUP_CORE = "core"
GROUP_DHW = "dhw"
GROUP_CIRCULATION = "circulation"
GROUP_BUFFER = "buffer"
GROUP_HC0 = "hc0"
GROUP_HC1 = "hc1"
GROUP_HC2 = "hc2"
GROUP_SCHEDULES = "schedules"
GROUP_DIAGNOSTICS = "diagnostics"

# Remko generated register definitions
FIELD_REGID = 0
FIELD_REGTYPE = 1
FIELD_UNIT = 2
FIELD_MINVALUE = 3
FIELD_MAXVALUE = 4
FIELD_FACTOR = 5
FIELD_ACTIVE = 6

ACTIVE_SUFFIX = "active"
CHANGED_SUFFIX = "changed"

# Registers definition list
# Format: (Entity_Key, [Register_ID, Type, Unit, Min, Max, Factor, Active], Supported_Models, Groups)
# fmt: off
REMKO_REGISTERS = [
    # --- core (always active, not selectable in Config/Options Flow) ---
    ("main_mode", ["1088", "select_input", "", "", "", "", True], {WSP}, {GROUP_CORE}),
    ("absence_mode", ["1893", "switch", "", "", "", "", True], ALL, {GROUP_CORE}),
    ("party_mode", ["1894", "switch", "", "", "", "", True], ALL, {GROUP_CORE}),
    ("user_profile", ["1936", "select_input", "", "", "", "", True], ALL, {GROUP_CORE}),
    ("temp_adjust", ["1946", "sensor_temp_inp", "ºC", -10.0, 10.0, "", True], ALL, {GROUP_CORE}),
    ("main_mode", ["1951", "select_input", "", "", "", "", True], {WKF}, {GROUP_CORE}),
    ("opmode", ["5001", "sensor_mode", "", "", "", "", True], ALL, {GROUP_CORE}),
    ("out_temp", ["5032", "sensor_temp", "ºC", "", "", "", True], ALL, {GROUP_CORE}),
    ("hp_state", ["5049", "sensor_mode", "", "", "", "", False], ALL, {GROUP_CORE}),
    ("damped_out_temp", ["5056", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_CORE}),
    # --- dhw ---
    ("dhw_opmode", ["1079", "select_input", "", 0, 16, "", False], ALL, {GROUP_DHW}),
    ("dhw_water_temp_req", ["1082", "sensor_temp_inp", "ºC", 20.0, 60.0, "", False], ALL, {GROUP_DHW}),
    ("dhw_hygiene_mode", ["1144", "sensor_mode", "", "", "", "", False], ALL, {GROUP_DHW}),
    ("dhw_tank_target_temp", ["5038", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_DHW}),
    ("dhw_water_temp", ["5039", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_DHW}),
    ("dhw_demand", ["5064", "sensor_standby", "", "", "", "", False], ALL, {GROUP_DHW}),
    ("dhw_storage_tank_status", ["5130", "sensor_standby", "", "", "", "", False], ALL, {GROUP_DHW}),
    ("dhw_energy_heating", ["5376", "sensor_en", "kWh", "", "", "", False], ALL, {GROUP_DHW}),
    ("dhw_pump_speed_rel", ["5575", "sensor_num", "%", "", "", "", False], ALL, {GROUP_DHW}),
    ("dhw_heating", ["5693", "action", "", "", "", "", False], ALL, {GROUP_DHW}),
    ("dhw_hygiene_status", ["5803", "sensor_standby", "", "", "", "", False], ALL, {GROUP_DHW}),
    # --- circulation ---
    ("circulation_target_temp", ["5041", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_CIRCULATION}),
    ("circulation_temp", ["5027", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_CIRCULATION}),
    ("circulation_demand", ["5133", "sensor_mode", "", "", "", "", False], ALL, {GROUP_CIRCULATION}),
    ("circulation_pump", ["5151", "binary_sensor", "", "", "", "", False], ALL, {GROUP_CIRCULATION}),
    # --- buffer ---
    ("buffer_target_temp", ["1220", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_BUFFER}),
    ("buffer_temp", ["5131", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_BUFFER}),
    # --- hc0 ---
    ("hc0_timemode", ["2149", "select_input", "", "", "", "", True], ALL, {GROUP_HC0}),
    ("hc0_actual_temp", ["5034", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_HC0}),
    ("hc0_flow_temp", ["5132", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_HC0}),
    ("hc0_pump_speed_rel", ["5576", "sensor_num", "%", "", "", "", False], ALL, {GROUP_HC0}),
    # --- hc1 ---
    ("hc1_fixed_temp_req", ["1974", "sensor_temp_inp", "ºC", 20.0, 60.0, "", False], ALL, {GROUP_HC1}),
    ("hc1_target_temp", ["5035", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_actual_temp", ["5036", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_pump_speed_abs", ["5044", "sensor_num", "rpm", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_room_temp", ["5048", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_flow_rate", ["5059", "sensor_num", "l/min", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_room_humidity", ["5067", "sensor_num", "%rH", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_op_mode", ["5068", "sensor_mode", "", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_power", ["5071", "sensor_num", "kW", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_room_target_temp", ["5077", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_heat_water_temp_req",["5085", "sensor_temp_inp", "ºC", 20.0, 60.0, "", False],ALL,{GROUP_HC1},),
    ("hc1_energy_heating", ["5089", "sensor_en", "kWh", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_energy_cooling", ["5093", "sensor_en", "kWh", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_return_temp", ["5123", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_flow_temp", ["5124", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_mixer_status", ["5156", "sensor_mode", "", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_mixer_position", ["5157", "sensor_num", "%", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_heating_actual_temp", ["5190", "sensor_temp", "ºC", "", "", "", True], ALL, {GROUP_HC1}),
    ("hc1_setpoint_adjust", ["5520", "sensor_temp", "K", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_absence", ["5525", "sensor_absence", "", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_timeprog_mode", ["5551", "sensor_timemode", "", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_pump_speed_rel", ["5577", "sensor_num", "%", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_hvac_mode", ["5711", "sensor_mode", "", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_setpoint_offset", ["5718", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_HC1}),
    ("hc1_pump_demand", ["5799", "binary_sensor", "", "", "", "", False], ALL, {GROUP_HC1}),
    # --- shared / multi-group ---
    ("mixed_temp", ["5055", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_HC0, GROUP_HC1}),
    ("room_climate", ["5148", "sensor_mode", "", "", "", "", False], ALL, {GROUP_HC0, GROUP_HC1}),
    # --- schedules ---
    ("timeprogram_dhw_a", ["1081", "timeprogram", "", "", "", "", False], ALL, {GROUP_SCHEDULES}),
    ("timeprogram_circ", ["1555", "timeprogram", "", "", "", "", False], ALL, {GROUP_SCHEDULES}),
    ("timeprogram_hc0_a", ["1785", "timeprogram", "", "", "", "", False], ALL, {GROUP_SCHEDULES}),
    ("timeprogram_dhw_b", ["1939", "timeprogram", "", "", "", "", False], ALL, {GROUP_SCHEDULES}),
    ("timeprogram_dhw_c", ["1940", "timeprogram", "", "", "", "", False], ALL, {GROUP_SCHEDULES}),
    ("timeprogram_hc0_b", ["1941", "timeprogram", "", "", "", "", False], ALL, {GROUP_SCHEDULES}),
    ("timeprogram_hc0_c", ["1942", "timeprogram", "", "", "", "", False], ALL, {GROUP_SCHEDULES}),
    # --- diagnostics (optional add-on group, not for everyday users) ---
    ("indoor_units_mode", ["1249", "sensor_mode", "", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("error_status", ["5002", "binary_sensor", "", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("hp_target_temp", ["5003", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("release_signal", ["5004", "binary_sensor", "", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("compressor_cutoff", ["5005", "binary_sensor", "", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("hp_mode", ["5006", "sensor_mode", "", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("heat_gen_status", ["5051", "binary_sensor", "", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("source_outlet_temp", ["5076", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("errorcode_outdoor", ["5078", "sensor_err", "", "", "", "", False], {WKF}, {GROUP_DIAGNOSTICS}),
    ("energy_electric", ["5105", "sensor_en", "kWh", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("source_inlet_temp", ["5107", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("source_pump_speed", ["5113", "sensor_num", "%", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("energy_thermal", ["5119", "sensor_en", "kWh", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("liquid_temp", ["5139", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("air_temp_mod", ["5145", "sensor_temp", "ºC", "", "", "", False], {WKF}, {GROUP_DIAGNOSTICS}),
    ("discharge_temp", ["5146", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("brine_inlet_temp", ["5158", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("switch_valve", ["5162", "binary_sensor", "", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("energy_provider_signal", ["5174", "sensor_mode", "", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("errorcode_indoor", ["5204", "sensor_err", "", "", "", "", False], {WKF}, {GROUP_DIAGNOSTICS}),
    ("compressor_frequency", ["5205", "sensor_freq", "Hz", "", "", "", False], {WKF}, {GROUP_DIAGNOSTICS}),
    ("pid_status", ["5213", "sensor_num", "%", "", "", "", False], {WKF}, {GROUP_DIAGNOSTICS}),
    ("power_own_use", ["5231", "sensor_el", "W", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("el_consumption", ["5320", "sensor_el", "W", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("th_consumption", ["5321", "sensor_el", "W", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("brine_outlet_temp", ["5466", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("source_flow_rate", ["5529", "sensor_num", "l/min", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("block_time_remaining", ["5572", "sensor_num", "min", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("energy_heating", ["5374", "sensor_en", "kWh", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("pump_speed_sec_rel", ["5578", "sensor_num", "%", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("hp_return_temp", ["5581", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("heating_flow_rate", ["5582", "sensor_num", "l/min", "", "", 0.1, False], ALL, {GROUP_DIAGNOSTICS}),
    ("energy_environmental", ["5600", "sensor_en", "kWh", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("water_inlet_temp", ["5609", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("water_outlet_temp", ["5610", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("suction_temp", ["5612", "sensor_temp", "ºC", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("evaporating_pressure", ["5613", "sensor_num", "bar", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("condensing_pressure", ["5614", "sensor_num", "bar", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("expansion_valve", ["5615", "sensor_num", "%", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("compressor_status", ["5625", "binary_sensor", "", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("source_pump", ["5722", "binary_sensor", "", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("compressor_starts", ["5822", "sensor_counter", "", 0, 65535, "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("compressor_hours", ["5824", "sensor_counter", "h", 0, "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("errorcode", ["5892", "sensor_err", "", "", "", "", False], {WKF}, {GROUP_DIAGNOSTICS}),
    ("fault_7103", ["7103", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7109", ["7109", "fault_record", "", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("fault_7150", ["7150", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7156", ["7156", "fault_record", "", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("fault_7206", ["7206", "fault_record", "", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("fault_7246", ["7246", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7255", ["7255", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7258", ["7258", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7259", ["7259", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7260", ["7260", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7263", ["7263", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7264", ["7264", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7267", ["7267", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7269", ["7269", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7270", ["7270", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7271", ["7271", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7272", ["7272", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7278", ["7278", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7282", ["7282", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7285", ["7285", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7287", ["7287", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7288", ["7288", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7289", ["7289", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7321", ["7321", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7322", ["7322", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7325", ["7325", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7326", ["7326", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_7332", ["7332", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_8101", ["8101", "fault_record", "", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
    ("fault_8109", ["8109", "fault_record", "", "", "", "", False], {WSP}, {GROUP_DIAGNOSTICS}),
    ("fault_8132", ["8132", "mode_record", "", "", "", "", False], ALL, {GROUP_DIAGNOSTICS}),
]
# fmt: on


def get_remko_regs(
    selected_model: str = WKF,
    enabled_groups: set[str] | None = None,
) -> dict:
    """Return register map for the selected heat pump model."""
    effective_groups = {GROUP_CORE} | set(enabled_groups or ())

    regs = {}
    for key, reg_data, supported_models, groups in REMKO_REGISTERS:
        if selected_model in supported_models:
            if not ((groups or set()) & effective_groups):
                continue
            regs[key] = (
                dict(enumerate(reg_data)) if isinstance(reg_data, list) else reg_data
            )
    return regs
