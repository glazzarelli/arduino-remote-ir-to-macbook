#!/usr/bin/env python3
"""
Generate a KiCad schematic from the Wokwi diagram.json.

Circuit: Arduino UNO with IR Receiver, DHT11, I2C LCD, and 3 LEDs.

Components:
  - U1: Arduino UNO R3
  - U2: IR Receiver (TSOP17xx) — connected to D11
  - U3: DHT11 — connected to D2
  - J1: LCD 16x2 I2C connector — connected to A4 (SDA), A5 (SCL)
  - D1 + R1: Red LED + 220Ω — connected to D7
  - D2 + R2: Yellow LED + 220Ω — connected to D6
  - D3 + R3: Green LED + 220Ω — connected to D5

Usage:
    .venv/bin/python generate-wokwi-schematic.py
"""

import kicad_sch_api as ksa


def p(gx, gy):
    """Convert grid units to mm. 1 grid unit = 1.27mm."""
    return (round(gx * 1.27, 2), round(gy * 1.27, 2))


def pin(sch, ref, pin_num):
    """Get pin position as (x, y) tuple."""
    pos = sch.get_component_pin_position(ref, pin_num)
    try:
        return (pos[0], pos[1])
    except TypeError:
        return (pos.x, pos.y)


def offset(pos, dx=0, dy=0):
    """Offset a position by dx, dy in mm."""
    return (round(pos[0] + dx, 2), round(pos[1] + dy, 2))


# Wire extension length from pins to labels (in mm)
STUB = 7.62   # 6 grid units
LABEL_OFF = 2.54  # label text offset from wire endpoint


def main():
    sch = ksa.create_schematic("Wokwi Arduino Circuit")

    # ═══════════════════════════════════════════════════════════
    # ARDUINO UNO R3 — Center of schematic
    # ═══════════════════════════════════════════════════════════
    sch.components.add(
        lib_id="MCU_Module:Arduino_UNO_R3",
        reference="U1",
        value="Arduino_UNO_R3",
        position=p(80, 60),
    )

    # --- Left-side digital pin stubs + labels (pins face LEFT) ---

    # D11 (pin 26) → IR_DAT
    d11 = pin(sch, "U1", "26")
    sch.wires.add(start=offset(d11, dx=-STUB), end=d11)
    sch.add_label("IR_DAT", position=offset(d11, dx=-STUB))

    # D2 (pin 17) → DHT_DAT
    d2 = pin(sch, "U1", "17")
    sch.wires.add(start=offset(d2, dx=-STUB), end=d2)
    sch.add_label("DHT_DAT", position=offset(d2, dx=-STUB))

    # D7 (pin 22) → LED_RED
    d7 = pin(sch, "U1", "22")
    sch.wires.add(start=offset(d7, dx=-STUB), end=d7)
    sch.add_label("LED_RED", position=offset(d7, dx=-STUB))

    # D6 (pin 21) → LED_YEL
    d6 = pin(sch, "U1", "21")
    sch.wires.add(start=offset(d6, dx=-STUB), end=d6)
    sch.add_label("LED_YEL", position=offset(d6, dx=-STUB))

    # D5 (pin 20) → LED_GRN
    d5 = pin(sch, "U1", "20")
    sch.wires.add(start=offset(d5, dx=-STUB), end=d5)
    sch.add_label("LED_GRN", position=offset(d5, dx=-STUB))

    # --- Right-side analog pin stubs + labels (pins face RIGHT) ---

    # SDA/A4 (pin 13) → LCD_SDA
    a4 = pin(sch, "U1", "13")
    sch.wires.add(start=a4, end=offset(a4, dx=STUB))
    sch.add_label("LCD_SDA", position=offset(a4, dx=STUB))

    # SCL/A5 (pin 14) → LCD_SCL
    a5 = pin(sch, "U1", "14")
    sch.wires.add(start=a5, end=offset(a5, dx=STUB))
    sch.add_label("LCD_SCL", position=offset(a5, dx=STUB))

    # --- Power pin stubs (top = +5V facing UP, bottom = GND facing DOWN) ---

    # +5V (pin 5) → extend UP
    v5 = pin(sch, "U1", "5")
    sch.wires.add(start=offset(v5, dy=-STUB), end=v5)
    sch.add_label("+5V", position=offset(v5, dx=LABEL_OFF, dy=-STUB))

    # GND (pin 29) → extend DOWN
    gnd = pin(sch, "U1", "29")
    sch.wires.add(start=gnd, end=offset(gnd, dy=STUB))
    sch.add_label("GND", position=offset(gnd, dx=LABEL_OFF, dy=STUB))

    # ═══════════════════════════════════════════════════════════
    # IR RECEIVER (TSOP17xx) — Upper-left area
    # Pins face RIGHT: 2=Vs, 3=OUT, 1=GND
    # ═══════════════════════════════════════════════════════════
    sch.components.add(
        lib_id="Interface_Optical:TSOP17xx",
        reference="U2",
        value="IR_Receiver",
        position=p(30, 18),
    )

    # Vs (pin 2) → +5V
    ir_vs = pin(sch, "U2", "2")
    sch.wires.add(start=ir_vs, end=offset(ir_vs, dx=STUB))
    sch.add_label("+5V", position=offset(ir_vs, dx=STUB))

    # OUT (pin 3) → IR_DAT
    ir_out = pin(sch, "U2", "3")
    sch.wires.add(start=ir_out, end=offset(ir_out, dx=STUB))
    sch.add_label("IR_DAT", position=offset(ir_out, dx=STUB))

    # GND (pin 1) → GND
    ir_gnd = pin(sch, "U2", "1")
    sch.wires.add(start=ir_gnd, end=offset(ir_gnd, dx=STUB))
    sch.add_label("GND", position=offset(ir_gnd, dx=STUB))

    # ═══════════════════════════════════════════════════════════
    # DHT11 SENSOR — Left area, below IR receiver
    # Pin 1=VDD (top), Pin 2=DATA (right), Pin 4=GND (bottom)
    # ═══════════════════════════════════════════════════════════
    sch.components.add(
        lib_id="Sensor:DHT11",
        reference="U3",
        value="DHT11",
        position=p(30, 40),
    )

    # VDD (pin 1) → +5V (extend UP)
    dht_vcc = pin(sch, "U3", "1")
    sch.wires.add(start=offset(dht_vcc, dy=-STUB), end=dht_vcc)
    sch.add_label("+5V", position=offset(dht_vcc, dx=LABEL_OFF, dy=-STUB))

    # DATA (pin 2) → DHT_DAT (extend RIGHT)
    dht_data = pin(sch, "U3", "2")
    sch.wires.add(start=dht_data, end=offset(dht_data, dx=STUB))
    sch.add_label("DHT_DAT", position=offset(dht_data, dx=STUB))

    # GND (pin 4) → GND (extend DOWN)
    dht_gnd = pin(sch, "U3", "4")
    sch.wires.add(start=dht_gnd, end=offset(dht_gnd, dy=STUB))
    sch.add_label("GND", position=offset(dht_gnd, dx=LABEL_OFF, dy=STUB))

    # ═══════════════════════════════════════════════════════════
    # I2C LCD 16x2 — Right area (4-pin connector)
    # Pins face LEFT: 1=GND, 2=VCC, 3=SDA, 4=SCL
    # ═══════════════════════════════════════════════════════════
    sch.components.add(
        lib_id="Connector_Generic:Conn_01x04",
        reference="J1",
        value="LCD_16x2_I2C",
        position=p(130, 58),
    )

    # Pin 1 → GND (extend LEFT)
    lcd_p1 = pin(sch, "J1", "1")
    sch.wires.add(start=offset(lcd_p1, dx=-STUB), end=lcd_p1)
    sch.add_label("GND", position=offset(lcd_p1, dx=-STUB))

    # Pin 2 → +5V (extend LEFT)
    lcd_p2 = pin(sch, "J1", "2")
    sch.wires.add(start=offset(lcd_p2, dx=-STUB), end=lcd_p2)
    sch.add_label("+5V", position=offset(lcd_p2, dx=-STUB))

    # Pin 3 → LCD_SDA (extend LEFT)
    lcd_p3 = pin(sch, "J1", "3")
    sch.wires.add(start=offset(lcd_p3, dx=-STUB), end=lcd_p3)
    sch.add_label("LCD_SDA", position=offset(lcd_p3, dx=-STUB))

    # Pin 4 → LCD_SCL (extend LEFT)
    lcd_p4 = pin(sch, "J1", "4")
    sch.wires.add(start=offset(lcd_p4, dx=-STUB), end=lcd_p4)
    sch.add_label("LCD_SCL", position=offset(lcd_p4, dx=-STUB))

    # ═══════════════════════════════════════════════════════════
    # RED LED + 220Ω RESISTOR
    # Pattern: LED_RED label → R1 pin1 → R1 pin2 → D1 pin1 → D1 pin2 → GND
    # ═══════════════════════════════════════════════════════════
    sch.components.add("Device:R", "R1", "220", position=p(32, 82))
    sch.components.add("Device:LED", "D1", "Red", position=p(32, 92))

    # Wire R1 pin 2 → D1 pin 1
    sch.add_wire_between_pins("R1", "2", "D1", "1")

    # LED_RED label → R1 pin 1 (extend UP)
    r1_p1 = pin(sch, "R1", "1")
    sch.wires.add(start=offset(r1_p1, dy=-5.08), end=r1_p1)
    sch.add_label("LED_RED", position=offset(r1_p1, dx=LABEL_OFF, dy=-5.08))

    # D1 pin 2 → GND (extend DOWN)
    d1_p2 = pin(sch, "D1", "2")
    sch.wires.add(start=d1_p2, end=offset(d1_p2, dy=5.08))
    sch.add_label("GND", position=offset(d1_p2, dx=LABEL_OFF, dy=5.08))

    # ═══════════════════════════════════════════════════════════
    # YELLOW LED + 220Ω RESISTOR
    # ═══════════════════════════════════════════════════════════
    sch.components.add("Device:R", "R2", "220", position=p(46, 82))
    sch.components.add("Device:LED", "D2", "Yellow", position=p(46, 92))

    sch.add_wire_between_pins("R2", "2", "D2", "1")

    r2_p1 = pin(sch, "R2", "1")
    sch.wires.add(start=offset(r2_p1, dy=-5.08), end=r2_p1)
    sch.add_label("LED_YEL", position=offset(r2_p1, dx=LABEL_OFF, dy=-5.08))

    d2_p2 = pin(sch, "D2", "2")
    sch.wires.add(start=d2_p2, end=offset(d2_p2, dy=5.08))
    sch.add_label("GND", position=offset(d2_p2, dx=LABEL_OFF, dy=5.08))

    # ═══════════════════════════════════════════════════════════
    # GREEN LED + 220Ω RESISTOR
    # ═══════════════════════════════════════════════════════════
    sch.components.add("Device:R", "R3", "220", position=p(60, 82))
    sch.components.add("Device:LED", "D3", "Green", position=p(60, 92))

    sch.add_wire_between_pins("R3", "2", "D3", "1")

    r3_p1 = pin(sch, "R3", "1")
    sch.wires.add(start=offset(r3_p1, dy=-5.08), end=r3_p1)
    sch.add_label("LED_GRN", position=offset(r3_p1, dx=LABEL_OFF, dy=-5.08))

    d3_p2 = pin(sch, "D3", "2")
    sch.wires.add(start=d3_p2, end=offset(d3_p2, dy=5.08))
    sch.add_label("GND", position=offset(d3_p2, dx=LABEL_OFF, dy=5.08))

    # ═══════════════════════════════════════════════════════════
    # SAVE
    # ═══════════════════════════════════════════════════════════
    output = "wokwi-circuit.kicad_sch"
    sch.save(output)

    print(f"Created: {output}")
    print()
    print("Components:")
    print("  U1: Arduino UNO R3")
    print("  U2: IR Receiver (TSOP17xx) on D11")
    print("  U3: DHT11 Sensor on D2")
    print("  J1: LCD 16x2 I2C on A4/A5")
    print("  D1/R1: Red LED + 220Ω on D7")
    print("  D2/R2: Yellow LED + 220Ω on D6")
    print("  D3/R3: Green LED + 220Ω on D5")
    print()
    print("Net Labels:")
    print("  +5V, GND — Power rails")
    print("  IR_DAT — D11 ↔ IR OUT")
    print("  DHT_DAT — D2 ↔ DHT DATA")
    print("  LCD_SDA — A4 ↔ LCD SDA")
    print("  LCD_SCL — A5 ↔ LCD SCL")
    print("  LED_RED — D7 ↔ R1")
    print("  LED_YEL — D6 ↔ R2")
    print("  LED_GRN — D5 ↔ R3")


if __name__ == "__main__":
    main()
