"""Remko MQTT registries."""

# Model definitions
WKF = "WKF"
WSP = "WSP"
ALL = {WKF, WSP}

# Remko generated register definitions
FIELD_REGID = 0
FIELD_REGTYPE = 1
FIELD_UNIT = 2
FIELD_MINVALUE = 3
FIELD_MAXVALUE = 4
FIELD_FACTOR = 5
FIELD_ACTIVE = 6

# (model, number key) -> (required mode register, expected value)
NUMBER_CONDITIONS = {
    (WSP, "hc0_fixed_temp_req"): ("1972", 1),
    (WSP, "fixed_temp_req"): ("1973", 1),
    (WSP, "hc2_fixed_temp_req"): ("2186", 1),
    (WSP, "hc3_fixed_temp_req"): ("1664", 1),
    (WSP, "hc4_fixed_temp_req"): ("2103", 1),
}

# Preserve existing unique IDs when a model needs a more specific label.
NUMBER_TRANSLATIONS = {(WSP, "fixed_temp_req"): "hc1_fixed_temp_req"}

# Registers definition list
# Format: (Entity_Key, [Register_ID, Type, Unit, Min, Max, Factor, Active], Supported_Models)
REMKO_REGISTERS = [
    ("heatpump", ["1003", "sensor_mode", "", "", "", "", False], ALL),
    ("dhw_opmode", ["1079", "select_input", "", 0, 16, "", False], ALL),
    ("timeprogram_dhw_a", ["1081", "timeprogram", "", "", "", "", False], ALL),
    ("water_temp_req", ["1082", "sensor_temp_inp", "ºC", 20.0, 60.0, "", False], ALL),
    ("circulation_type", ["1085", "sensor_mode", "", "", "", "", False], ALL),
    ("main_mode", ["1088", "select_input", "", "", "", "", True], {WSP}),
    ("dhw_enabled", ["1137", "sensor_mode", "", "", "", "", False], ALL),
    ("hygiene_mode", ["1144", "sensor_mode", "", "", "", "", False], ALL),
    ("hc1_enabled", ["1145", "sensor_mode", "", "", "", "", False], ALL),
    ("buffer_target_temp", ["1220", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("indoor_units_mode", ["1249", "sensor_mode", "", "", "", "", False], ALL),
    ("hc1_dewpoint_control", ["1271", "sensor_mode", "", "", "", "", False], ALL),
    ("circulation_enabled", ["1274", "sensor_mode", "", "", "", "", False], ALL),
    ("hc1_room_control", ["1285", "select_input", "", "", "", "", False], ALL),
    ("hc0_room_control", ["1287", "select_input", "", "", "", "", False], ALL),
    ("timeprogram_circ", ["1555", "timeprogram", "", "", "", "", False], ALL),
    ("storage_tank_type", ["1561", "sensor_mode", "", "", "", "", False], ALL),
    (
        "heating_power_limit_reduced",
        ["1566", "sensor_percent_inp", "%", 30, 100, "", False],
        ALL,
    ),
    (
        "heating_power_limit_normal",
        ["1576", "sensor_percent_inp", "%", 30, 100, "", False],
        ALL,
    ),
    ("hc3_heating_circ_mode", ["1664", "select_input", "", 0, 1, "", False], {WSP}),
    ("hc2_room_control", ["1757", "select_input", "", "", "", "", False], ALL),
    ("timeprogram_hc_a", ["1785", "timeprogram", "", "", "", "", False], ALL),
    ("absence_mode", ["1893", "switch", "", "", "", "", True], ALL),
    ("party_mode", ["1894", "switch", "", "", "", "", True], ALL),
    ("user_profile", ["1936", "select_input", "", "", "", "", True], ALL),
    ("timeprogram_dhw_b", ["1939", "timeprogram", "", "", "", "", False], ALL),
    ("timeprogram_dhw_c", ["1940", "timeprogram", "", "", "", "", False], ALL),
    ("timeprogram_hc_b", ["1941", "timeprogram", "", "", "", "", False], ALL),
    ("timeprogram_hc_c", ["1942", "timeprogram", "", "", "", "", False], ALL),
    ("temp_adjust", ["1946", "sensor_temp_inp", "ºC", -10.0, 10.0, "", True], ALL),
    ("main_mode", ["1951", "select_input", "", "", "", "", True], {WKF}),
    ("system_separation", ["1967", "sensor_mode", "", "", "", "", False], ALL),
    ("heating_circ_mode", ["1972", "switch", "", "", "", "", False], {WKF}),
    ("hc0_heating_circ_mode", ["1972", "select_input", "", 0, 1, "", False], {WSP}),
    ("hc1_heating_circ_mode", ["1973", "select_input", "", 0, 1, "", False], {WSP}),
    ("fixed_temp_req", ["1974", "sensor_temp_inp", "ºC", 20.0, 60.0, "", False], {WKF}),
    ("fixed_temp_req", ["1974", "sensor_temp_inp", "ºC", 10.0, 60.0, "", False], {WSP}),
    (
        "hc0_fixed_temp_req",
        ["1975", "sensor_temp_inp", "ºC", 10.0, 50.0, "", False],
        {WSP},
    ),
    (
        "hc3_fixed_temp_req",
        ["1996", "sensor_temp_inp", "ºC", 10.0, 60.0, "", False],
        {WSP},
    ),
    ("hc4_heating_circ_mode", ["2103", "select_input", "", 0, 1, "", False], {WSP}),
    (
        "hc4_fixed_temp_req",
        ["2105", "sensor_temp_inp", "ºC", 10.0, 60.0, "", False],
        {WSP},
    ),
    ("timemode", ["2149", "select_input", "", "", "", "", True], ALL),
    ("hc2_heating_circ_mode", ["2186", "select_input", "", 0, 1, "", False], {WSP}),
    (
        "hc2_fixed_temp_req",
        ["2187", "sensor_temp_inp", "ºC", 10.0, 60.0, "", False],
        {WSP},
    ),
    ("opmode", ["5001", "sensor_mode", "", "", "", "", True], ALL),
    ("error_status", ["5002", "binary_sensor", "", "", "", "", False], ALL),
    ("hp_target_temp", ["5003", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("release_signal", ["5004", "binary_sensor", "", "", "", "", False], ALL),
    ("compressor_cutoff", ["5005", "binary_sensor", "", "", "", "", False], ALL),
    ("hp_mode", ["5006", "sensor_mode", "", "", "", "", False], ALL),
    ("circulation_temp", ["5027", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("out_temp", ["5032", "sensor_temp", "ºC", "", "", "", True], ALL),
    ("actual_temp", ["5034", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("hc1_target_temp", ["5035", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("hc1_actual_temp", ["5036", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("dhw_tank_target_temp", ["5038", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("water_temp", ["5039", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("circulation_target_temp", ["5041", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("hc1_pump_speed_abs", ["5044", "sensor_num", "rpm", "", "", "", False], ALL),
    ("hc1_room_temp", ["5048", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("hp_state", ["5049", "sensor_mode", "", "", "", "", False], ALL),
    ("heat_gen_status", ["5051", "binary_sensor", "", "", "", "", False], ALL),
    ("mixed_temp", ["5055", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("damped_out_temp", ["5056", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("hc1_flow_rate", ["5059", "sensor_num", "l/min", "", "", "", False], ALL),
    ("dhw_demand", ["5064", "sensor_mode", "", "", "", "", False], ALL),
    ("hc1_room_humidity", ["5067", "sensor_num", "%rH", "", "", "", False], ALL),
    ("hc1_op_mode", ["5068", "sensor_mode", "", "", "", "", False], ALL),
    ("hc1_power", ["5071", "sensor_num", "kW", "", "", "", False], ALL),
    ("source_outlet_temp", ["5076", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("hc1_room_target_temp", ["5077", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("errorcode_outdoor", ["5078", "sensor_err", "", "", "", "", False], ALL),
    (
        "heat_water_temp_req",
        ["5085", "sensor_temp_inp", "ºC", 20.0, 60.0, "", False],
        ALL,
    ),
    ("hc1_energy_heating", ["5089", "sensor_en", "kWh", "", "", "", False], ALL),
    ("hc1_energy_cooling", ["5093", "sensor_en", "kWh", "", "", "", False], ALL),
    ("energy_electric", ["5105", "sensor_en", "kWh", "", "", "", False], ALL),
    ("source_inlet_temp", ["5107", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("source_pump_speed", ["5113", "sensor_num", "%", "", "", "", False], ALL),
    ("energy_thermal", ["5119", "sensor_en", "kWh", "", "", "", False], ALL),
    ("hc1_return_temp", ["5123", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("hc1_flow_temp", ["5124", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("storage_tank_status", ["5130", "sensor_mode", "", "", "", "", False], ALL),
    ("buff_temp", ["5131", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("hp_flow_temp", ["5132", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("circulation_demand", ["5133", "sensor_mode", "", "", "", "", False], ALL),
    ("liquid_temp", ["5139", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("air_temp_mod", ["5145", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("discharge_temp", ["5146", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("hc1_room_climate", ["5148", "sensor_mode", "", "", "", "", False], ALL),
    ("circulation_pump", ["5151", "binary_sensor", "", "", "", "", False], ALL),
    ("hc1_mixer_status", ["5156", "sensor_mode", "", "", "", "", False], ALL),
    ("hc1_mixer_position", ["5157", "sensor_num", "%", "", "", "", False], ALL),
    ("brine_inlet_temp", ["5158", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("switch_valve", ["5162", "binary_sensor", "", "", "", "", False], ALL),
    ("energy_provider_signal", ["5174", "sensor_mode", "", "", "", "", False], ALL),
    ("heating_actual_temp", ["5190", "sensor_temp", "ºC", "", "", "", True], ALL),
    ("errorcode_indoor", ["5204", "sensor_err", "", "", "", "", False], ALL),
    ("compressor_frequency", ["5205", "sensor_freq", "Hz", "", "", "", False], ALL),
    ("pid_status", ["5213", "sensor_num", "%", "", "", "", False], {WKF}),
    ("power_own_use", ["5231", "sensor_el", "W", "", "", "", False], ALL),
    ("el_consumption", ["5320", "sensor_el", "W", "", "", "", False], ALL),
    ("th_consumption", ["5321", "sensor_el", "W", "", "", "", False], ALL),
    ("energy_heating", ["5374", "sensor_en", "kWh", "", "", "", False], ALL),
    ("energy_dhw_heating", ["5376", "sensor_en", "kWh", "", "", "", False], ALL),
    ("brine_outlet_temp", ["5466", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("hc1_setpoint_adjust", ["5520", "sensor_temp", "K", "", "", "", False], ALL),
    ("hc1_absence", ["5525", "sensor_mode", "", "", "", "", False], ALL),
    ("source_flow_rate", ["5529", "sensor_num", "l/min", "", "", "", False], ALL),
    ("hc1_timeprog_mode", ["5551", "sensor_mode", "", "", "", "", False], ALL),
    ("block_time_remaining", ["5572", "sensor_num", "min", "", "", "", False], ALL),
    ("dhw_pump_speed_rel", ["5575", "sensor_num", "%", "", "", "", False], ALL),
    ("pump_speed_rel", ["5576", "sensor_num", "%", "", "", "", False], ALL),
    ("hc1_pump_speed_rel", ["5577", "sensor_num", "%", "", "", "", False], ALL),
    ("pump_speed_sec_rel", ["5578", "sensor_num", "%", "", "", "", False], ALL),
    ("hp_return_temp", ["5581", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("heating_flow_rate", ["5582", "sensor_num", "l/min", "", "", 0.1, False], ALL),
    ("energy_environmental", ["5600", "sensor_en", "kWh", "", "", "", False], ALL),
    ("water_inlet_temp", ["5609", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("water_outlet_temp", ["5610", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("suction_temp", ["5612", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("evaporating_pressure", ["5613", "sensor_num", "bar", "", "", "", False], ALL),
    ("condensing_pressure", ["5614", "sensor_num", "bar", "", "", "", False], ALL),
    ("expansion_valve", ["5615", "sensor_num", "%", "", "", "", False], ALL),
    ("compressor_status", ["5625", "binary_sensor", "", "", "", "", False], ALL),
    ("dhw_heating", ["5693", "action", "", "", "", "", False], ALL),
    ("hc1_hvac_mode", ["5711", "sensor_mode", "", "", "", "", False], ALL),
    ("hc1_setpoint_offset", ["5718", "sensor_temp", "ºC", "", "", "", False], ALL),
    ("source_pump", ["5722", "binary_sensor", "", "", "", "", False], ALL),
    ("hc1_pump_demand", ["5799", "binary_sensor", "", "", "", "", False], ALL),
    ("hygiene_status", ["5803", "sensor_mode", "", "", "", "", False], ALL),
    ("compressor_starts", ["5822", "sensor_counter", "", 0, 65535, "", False], ALL),
    ("compressor_hours", ["5824", "sensor_counter", "h", 0, "", "", False], ALL),
    ("refrigerant", ["5891", "sensor_mode", "", "", "", "", False], ALL),
    ("errorcode", ["5892", "sensor_err", "", "", "", "", False], ALL),
]


def get_remko_regs(selected_model: str = WKF) -> dict:
    """Return register map for the selected heat pump model."""
    regs = {}
    for key, reg_data, supported_models in REMKO_REGISTERS:
        if selected_model in supported_models:
            if isinstance(reg_data, list):
                reg_dict = dict(enumerate(reg_data))
            else:
                reg_dict = reg_data
            regs[key] = reg_dict
    return regs
