# Car Scanner custom configurations

These files configure an oil-temperature display for the Porsche 996 OBD2
project. The project targets the ME7.8 DME; the configuration uses KWP
communication to access fields only exposed through KWP.

## Theory of Operation

These settings were tested with a vLinker FS r2 adapter in Bluetooth MFi mode on iPhone.  The OBD standard PIDs (01 commands) are read using ISO 9141-2, and the custom/extended PIDs are accessed from the ECU via KWP ISO 14230-4.  The OBD adapter should be added in the Car Scanner app utilizing the ISO 9141-2 protocol (or just leave it on auto detect).  The custom PIDs defined in the files include the commands necessary to switch to ISO 14230-4.  These custom definitions allow both protocols to operate in the app at the same time so you can display either standard or custom PIDs on the same dashboard.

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

From here you have a "standard" setup and we can now move on to moving the files over and importing them. 

## Files

[`custompids.csp`] defines the oil-temperature custom PID.
  * It sends request `2106`
  * Uses the expression `AI*0.75-48` to convert to degrees C (although the Car Scanner app will automatically convert to the configured "presentation" units)
  * Has PID ID `100007` defined in the file, although this will be overridden when the file is imported (see Importing notes below).
  * Its adapter command setting is `ATSP5\ATSH8111F1`, which allows the command to be sent using ISO 14230-4.
[`dashboardv2.json`] defines a two-page dashboard.
  * Page 1 contains a gauge connected to PID ID `100007`
  * Page 2 is empty.

Move the files to your device using web download or similar methods.

## Importing

Once the "standard" setup is complete, pickup here.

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
