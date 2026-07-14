# WaveStudio for EE

A professional waveform visualization tool for Electrical Engineering students and professionals, built with Python and Tkinter.

## Features
* **Multiple Waveforms**: Support for Sine, Square, Triangle, and Custom waveforms.
* **Custom Freehand**: Draw one period of a waveform by hand and watch the software repeat it automatically across the chart.
* **Overlaying**: View multiple waveforms on the same graph with different colors and auto-generated or custom legend names.
* **Unit Selection**: Switch seamlessly between Volts (V) and millivolts (mV).
* **Editable**: Double-click any active waveform in the list to load and edit its properties in real-time.
* **Interactive Chart**: Scrollable control panel and an "Oscillations" slider to dynamically adjust how many periods are shown on the chart.
* **Clean Export**: Save your charts directly to PNG, JPEG, SVG, or PDF with a clean white background and tight borders.

## Requirements
* Python 3.10+
* `numpy`
* `scipy`
* `matplotlib`

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/kbkherathlknknb-cmyk/wavestudio.git
   cd wavestudio
   ```

2. Install the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

Run the main Python script:
```bash
python sinwave_studio.py
```

## Build Standalone Executable

You can build a standalone `.exe` file that doesn't require Python using PyInstaller:

```bash
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed --name "WaveStudio" sinwave_studio.py
```
The resulting executable will be placed in the `dist` folder.

## License
This project is licensed under the MIT License.
