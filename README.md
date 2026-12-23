# Stream Deck Dreo

Turn a Stream Deck key into a fan preset. Add **Dreo Fan → Custom Control** as many times as you like. Each key can change one setting or recall a combination.

| Goal | Configure the key |
| --- | --- |
| Toggle power | Choose **Toggle** under Power. |
| Set a steady speed | Choose **Normal** and a speed supported by your fan. |
| Adjust speed | Choose **Increase by 1** or **Decrease by 1**. |
| Aim at a spot | Select **fixed** and enter horizontal and vertical angles. |
| Recall a swing pattern | Set the swing in the Dreo app, check **Direction only**, then click **Save current fan to key**. |

## Requirements

- Windows 10 or 11 on x64, Elgato Stream Deck 7.6 or later with Node.js 24 support, and 64-bit CPython 3.11–3.14 with Tk and pip.
- A Dreo account with an email and password, an online fan paired to that account, and internet access. Commands use Dreo Cloud through [pydreo-cloud](https://pypi.org/project/pydreo-cloud/).
- One selected fan per Windows account. Switching the selected fan redirects all keys. Review saved speeds and angles after switching models.

Development testing used Stream Deck 8, Python 3.14 and a DR-HPF008S. Other models may expose different controls. This is an independent project.

## Install

1. Open Stream Deck once, then quit it from the Windows system tray.
2. Download the repository as a ZIP and extract it, or clone it. Open PowerShell in the folder containing `install.py`.
3. Run the following command with your regular Windows account.

   ```powershell
   python install.py
   ```

4. Start Stream Deck and drag **Dreo Fan → Custom Control** to a key. Click **Connect**. Enter the credentials in the local Dreo dialog, sign in, select the fan and click **Connect selected fan**.
5. Close the dialog and click **Refresh**. Set a key title, choose the settings to change and click **Save key**. Leave other controls blank.

The installer checks the pinned wheel hashes, creates a private Python environment under `%LOCALAPPDATA%\StreamDeckDreo`, then copies the plugin into the current user's Stream Deck plugins folder. Keep the Python installation available. Rerun the installer with Stream Deck closed to update.

## Capture and recall

Adjust the fan in the Dreo app and wait until it settles. **Save current fan to key** immediately replaces the selected key's settings. **Undo** restores the previous settings while the editor remains open. **Reset key** clears the configuration.

A capture stores the reported power, airflow, active direction and supported light settings. It skips child lock, panel sound and display switches. **Direction only** leaves power, speed and lights alone. **Read angles from fan** fills the angle fields for editing before saving.

Captures are independent copies. Changes to a Favourite in the phone app do not sync. A preset can issue several cloud commands in sequence. If one fails, earlier changes may already have taken effect.

## Privacy and troubleshooting

- Sign-in uses the password format required by Dreo's [official integration](https://github.com/dreo-team/hass-dreoverse/blob/master/custom_components/dreo/config_flow.py) over HTTPS. The plugin does not save your password. The session token, selected device identifier and capabilities are protected with Windows DPAPI in `%LOCALAPPDATA%\StreamDeckDreo\session.bin`. Programs running as your Windows user may be able to read that data.
- Key settings and titles are saved in your Stream Deck profile. Review them before sharing a profile. Never share the session file, account details or unredacted device responses.
- If a key shows an alert, check that the fan is online and the key has saved settings. If the session has expired, open **Account**, sign in again and refresh. For setup problems, check that Python includes Tk and the Stream Deck app has fully exited before installation.
- To disconnect, select **Account → Forget this connection**. This removes the local session. It does not revoke tokens on Dreo's servers.
- To uninstall, disconnect, quit Stream Deck, and remove only `com.streamdeckdreo.fan.sdPlugin` from `%APPDATA%\Elgato\StreamDeck\Plugins` and the dedicated `%LOCALAPPDATA%\StreamDeckDreo` folder.

## Development

Run the offline tests from the repository root after installation. They use synthetic fan data and temporary files.

```powershell
& "$env:LOCALAPPDATA\StreamDeckDreo\venv\Scripts\python.exe" -B -m unittest discover -s tests -v
node --check com.streamdeckdreo.fan.sdPlugin/main.js
```

The plugin uses Stream Deck's built-in Node runtime for the action and a Python helper for device communication. The property inspector receives the selected model's control definitions and captured settings. Credentials remain outside Stream Deck. The included fan icon is the default key and action-list icon. No user profiles or third-party icon packs are required.
