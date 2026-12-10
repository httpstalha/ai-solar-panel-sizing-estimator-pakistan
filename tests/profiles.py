"""Shared sample households / appliance lists for tests."""

SMALL_HOME = {"monthly_units_kwh": 250, "city": "Karachi", "roof_area_sqft": 500,
              "backup_hours": 2, "tariff_pkr": 45.0}
FAMILY_HOME = {"monthly_units_kwh": 600, "city": "Lahore", "roof_area_sqft": 800,
               "backup_hours": 4, "tariff_pkr": 60.0}
LARGE_HOME = {"monthly_units_kwh": 1300, "city": "Bahawalpur", "roof_area_sqft": 1500,
              "backup_hours": 6, "tariff_pkr": 70.0}
SMALL_BUSINESS = {"monthly_units_kwh": 2400, "city": "Faisalabad",
                  "roof_area_sqft": 2500, "backup_hours": 0, "tariff_pkr": 65.0}

APPLIANCE_LIST = [
    {"appliance": "ceiling_fan", "quantity": 4},
    {"appliance": "led_bulb", "quantity": 8},
    {"appliance": "fridge", "quantity": 1},
    {"appliance": "ac_1_5_ton_inverter", "quantity": 2},
    {"appliance": "tv_led", "quantity": 1},
    {"appliance": "router", "quantity": 1},
]
