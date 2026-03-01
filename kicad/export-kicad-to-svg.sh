#!/bin/bash
rm -f circuit.svg
kicad-cli sch export svg --output ./ circuit.kicad_sch
