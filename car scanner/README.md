# Car Scanner custom configurations

These files configure an oil-temperature display for the Porsche 996 OBD2
project. The project targets the ME7.8 DME, but for reading just temperatures, should work with ME7.2 as well.  The configuration uses KWP
communication to access fields only exposed through KWP.

## Theory of Operation

These settings were tested with a vLinker FS r2 adapter in Bluetooth MFi mode on iPhone.  The OBD standard PIDs (01 commands) are read using ISO 9141-2, and custom/extended PIDs are accessed from the ECU via KWP ISO 14230-4.  The OBD adapter should be added in the Car Scanner app utilizing ISO 14230-4.  Getting both protocols to work at the same time might be possible, but adds a ton of latency switching back and forth from ISO 9141-2 to ISO 14230-4.  I recommend using a second app for "regular" OBD scanner type operations like reading and clearing fault codes or otherwise accessing "mode 01" PIDs.

The setup described below limits the usability of the app to JUST the extended temperature values that we are reading from the manufacturer LID/PID fields.  It basically limits a TON of the rest of the features the app provides.  Be warned/aware.

## From Scratch Setup

1. Install the Car Scanner ELM OBD2 app and open.
2. Select Language.
3. Agree to license.
4. Select preferred interface settings (recommend Dark mode).
5. Select your preferred units (recommend matching to what your dash uses, so MPH, and degrees F for US cars).
6. Select car brand "Porsche" and when presented with the list of "Profiles" (Cayenne Turbo (gen. II 2011-2017), Macan 3.0 MCT, etc), select the "OBD-II / EOBD" profile.
7. Complete the Fuel consumption questionaire.  (Gasoline, , adjust fuel price, 3.6L displacement, 6 cylinders)
8. At this point you need to be in the car with your OBD adapter installed on the OBD port and the key/ignition in the ON position.  Press the big green CONNECT button and select the appropriate settings for your adapter.  This was tested with a vLinker FS which is "Bluetooth MFi".  This is where the work flow gets a little wonky.  I had to pair the vLinker FS through the iPhone settings first.  No matter what I did the adapter would not show up within the Car Scanner app Bluetooth scan, but when I selected "Next" without having an adapter added it took me to a page to select the now already paired vLinkerFS.
9. Hit the big green CONNECT button at the bottom and validate that the "standard" settings allow you to access the ECU. (ELM connected, ECU connected)

From here you have a "standard" setup allowing mode 01 PID access, but we need to tune a few things to get to the oil tmep. 

10. Settings->OBD-II ELM327 Adapter: The custom PIDs that we import below don't work well with some of the compatibility and optimizations the app uses.  Disable all of these in the Settings->OBD-II ELM327 Adapter->[Optimizations, Compatibility patches] menus.
11. Settings->OBD-II ELM327 Adapter->ECU connection settings: We need to change a bunch in here.  
11a. The custom PIDs that we import below don't work well in combination with the standard mode 01 PIDs.  Disable standard OBD2 PIDs in Settings->OBD-II ELM327 Adapter->ECU connection settings.
11b. We need to use a custom inittialization string.  Under Settings->OBD-II ELM327 Adapter->ECU connection settings select "Custom" and change the custom initialization string to match:
ATD
ATZ
ATE0
ATS0
ATH0
ATL0
ATKW0
ATSP5
ATSH8111F1
11c. Make sure the following fields are blank: decode positive response to confirm successful connection (unchecked)
11d. Custom functional header, PID command to check connection, and tester present command should all be blank


## Files

[`custompids.csp`] defines the temperature custom PIDs.
  * It sends request `2106`
  * Uses the expression `AI*0.75-48` to convert to degrees C (although the Car Scanner app will automatically convert to the configured "presentation" units)
  * Has PID ID `100007` defined in the file, although this will be overridden when the file is imported (see Importing notes below).
  * Its adapter command setting is `ATSP5\ATSH8111F1`, which allows the command to be sent using ISO 14230-4.
[`dashboardv2.json`]
  * Page 1 contains a oil, coolant, and engine compartment gauge.

Move the files to your device using web download or similar methods.

## Importing

1. Import `custompids.csp` into Car Scanner using the Settings->Sensors->User-created (custom) sensors->Import button.  Select the file from wherever it was downloaded and saved.  You will see "Oil Temperature" appear.  TAKE NOTE OF THE ID=###### in the listing!!  If you're installing from scratch, this should be ID=100001.
2. Import `dashboardv2.json` as a dashboard using Settings->Dashboard->Restore Dashboard.  It performs this import silently.
3. IMPORTANT!!!  After importing the dashboard you need to validate that the sensor PID ID used in the dashboard matches the sensor PID that is assigned to the sensor by the app when the custompids.csp file is imported!  Do this by selecting Dashboard from the Main Menu (you will need to be connected to the car or in Demo mode (bottom right) to access Dashboards).  When the Dashboard opens, if you see "Oil Temp" on the gauge, you're all set.  If it says "Not Selected" on the gauge, you need to update the ID.
3-a. Double tap on the gauge and select "Customize".  Click on "Sensor->not selected" and choose "Select Sensor" from the menu.  Use the search bar at the top and type in "Oil" which should bring up our imported sensor.  Select "Oil Temperature"

Import menu names can vary between Car Scanner versions and platforms. Import
the custom PID before the dashboard so the dashboard's reference to PID ID
`100007` can resolve.

## Notes

- Keep the dashboard's PID ID in sync with the ID in `custompids.csp` if you
  change or recreate the custom PID.
