# Princess Maker: Go! Go! Princess, English Patch

An English translation patch for *Princess Maker: Go! Go! Princess*, the 1999 PlayStation spin-off of the Princess
Maker series.

This repository holds the translation's source: the English script, the patch code and the tools that build an English
disc from **your own copy** of the game. It does not contain the game. BPS patches are available in
[releases](https://github.com/moonanon/princess-maker-go-go-princess-en/releases).

The script is localized rather than translated word for word, in the same house style as my other patches:
natural dialogue and each character's own voice, keeping the meaning, the jokes and the tone of the Japanese.
Names are in Western order, without honorifics. The text is drawn at proportional widths, and menus and other
text drawn as pictures are redrawn in English.

**The whole game is fully playable in English.** Issue reports are welcome, whether it's a bug or a line that reads
awkwardly. I tend to keep refining things, so there may be further releases, but the patch is perfectly playable as it
is.

# About the Game

*Go! Go! Princess* is *Princess Maker* as a **board game**. Even if you're not into these kinds of games, the
concept of *everyone playing Princess Maker at once* is a nice catch. As a plus, every daughter is present in
this crossover this time around, (*Legend of Another World*'s Melody got no invite for *Pocket Operation*).

## Screenshots

| | |
| --- | --- |
| ![The King sets the standard for a princess](docs/screenshots/king.png) | ![A minister reports on the forest](docs/screenshots/minister.png) |
| ![The faery, on Maria and her job](docs/screenshots/faery.png) | ![A daughter at the start of the game](docs/screenshots/daughter.png) |
| ![A battle on the board](docs/screenshots/battle.png) | ![The opening narration](docs/screenshots/opening.png) |

### A few lines

> **The King:** Beauty and grace are not enough. Only one with courage and wisdom is worthy.

> **The King:** Hmm, I'm so bored, so terribly bored. I'm sick of the faces in this castle.

> **The faery:** Maria seems to have forgotten all about her job.

> **A minister:** The lumber mill has cut down so many trees that the forest may soon run out.

> **The Faery Queen:** I stand by those who chase their dreams. Dreams choose those who never give up...

> **Loudon, the painter:** There, it's done! Art itself! An explosion of beauty!\
> **Your daughter:** Oh, my! Father would faint if he saw this.

> **Leftall:** Heh heh heh! You need more training. Come to my dojo and I'll toughen you up.\
> **Your daughter:** Oooh, I'm seeing stars...

> **Your daughter:** Well, this is where it all begins. I'm starting to get nervous. I'll do my best to become a
> princess, so cheer me on, Father!

## Playing

**Cross confirms and Circle cancels**, the other way round from the Japanese game.

## Applying the patch

You'll need your own dump of the game (a `.bin` of 692,285,328 bytes, md5 `50a09058a3e4c455b360621a24e41e7d`) and a BPS patcher like [Flips](https://github.com/Alcaro/Flips). Grab the
`.bps` file from the [latest release](https://github.com/moonanon/princess-maker-go-go-princess-en/releases/latest), open it in Flips, pick your
dump, and it'll save a patched copy. If Flips says the patch isn't intended for your file, you've got a
different version of the game or a bad dump.

The easiest way is to make a copy of the disc folder and replace the `.bin` in it with the patched file, using the same
file name so that the `.cue` still finds it.

**The patch doesn't include the translated opening movie.** The English version is re-encoded from the game's own video, and I'd rather not
distribute that. If you want it, you'll have to build the disc yourself by following the steps under
[Building the English disc](#building-the-english-disc), which include making the movie.

## Requirements

- Python 3.10 or later and the packages in [`requirements.txt`](requirements.txt): `pip install -r requirements.txt`
- Fonts, all free and open-licensed (copies with their licences are in `src/font/`): [Nunito](https://fonts.google.com/specimen/Nunito), [Comfortaa](https://fonts.google.com/specimen/Comfortaa), [Abaddon](https://caffinate.itch.io/abaddon)

## Building the English disc

You need:

- Your dump of *Princess Maker - Go! Go! Princess (Japan)* as a bin/cue: one data track, 692,285,328 bytes, md5 of the
  `.bin` `50a09058a3e4c455b360621a24e41e7d`.
- Python 3.10 or newer.
- About 700 MB of free space.

Clone the repository, copy your disc image to `roms/Princess Maker - Go! Go! Princess (Japan).bin` (that exact name),
then run in the repository folder:

    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    .venv/bin/python tools/movie/make.py    # the opening with subtitles (optional, takes a minute or two)
    .venv/bin/python tools/rom/build.py

On Windows use `py -m venv .venv`, `.venv\Scripts\pip` and `.venv\Scripts\python`.

The English disc is written to `build/go-go-princess-en.bin` and `build/go-go-princess-en.cue`. Open the `.cue` in your
emulator. The build takes a few minutes, ends with `0 errors` and prints the new image's md5.

## Known issues

- The game has not been played through in English: many events, quests and
  endings have never been seen on screen, so some lines may overflow their box or read oddly in context.
- No lyrics were ever published for the opening song, so its subtitles are translated by ear. Voices are in Japanese.
- Savestates made on the Japanese disc, or on an earlier build, keep old text and code: start from a memory card save
  or a new game.

## AI disclosure

AI was used to make this translation. It translated the script from the Japanese, with direction and corrections by a human
editor. It also helped with the reverse engineering: the patch code, the redrawn lettering, the build tools, and additional
tooling.

## Credits

- Translation, patch code and graphics: **moonanon**.
- Fonts, in `src/font/`: [Abaddon](src/font/abaddon-LICENSE.txt) by Nathan Scott (CC0),
  [Nunito](src/font/nunito-OFL.txt) and [Comfortaa](src/font/comfortaa-OFL.txt) (SIL Open Font License).

*Princess Maker: Go! Go! Princess* © 1999 Ninelives. *Princess Maker* © Gainax. This is an unofficial fan translation, not affiliated with or endorsed by the rights
holders. Never distribute the disc image, original or patched.
