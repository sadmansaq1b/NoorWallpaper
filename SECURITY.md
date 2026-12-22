# Security

Noor al-Qalb runs on your own PC with normal user rights. It needs no admin access and only
writes to its own folder and `%LOCALAPPDATA%\NoorWallpaper`. It opens no network connections, with one exception:
if you turn on the weather, it sends the city name you search for, and then that city's position about once an
hour, to `open-meteo.com`. It never reads your computer's location.

There is also the optional `get_backgrounds.bat` / `get_backgrounds.py`. It runs only
when you start it, and only downloads photos from `images.pexels.com` into the `backgrounds`
folder.

If you find a security problem, please report it privately: on GitHub, open the
**Security** tab of this repository and choose **Report a vulnerability**. Please do not
open a public issue for it.

Fixes go into the latest version on `main`. There are no older supported versions.
