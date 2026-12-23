# Where this fits

Facts read on 2026-12-22 from the projects' own pages, or reports where noted. These projects
move fast, so check before quoting. If we've got one wrong, open an issue.

The first draft of this plan said no unified offline tool exists. **That isn't true**, and
we'd rather say so ourselves. Commercial Windows software such as ACDSee Photo Studio Ultimate
already combines photo management, RAW editing and layers. The narrower claim we'd stand behind:

> We haven't found a free, open-source, Linux-first program that keeps catalogue, RAW
> developing **and** full layered editing in one editable history.

## The neighbours

| program | what it already does well | what it isn't |
|---|---|---|
| [RapidRAW](https://github.com/CyberTimon/RapidRAW) (AGPL-3.0) | **The closest to this plan.** GPU editing, albums, virtual copies, AI masks, clone and heal, local AI, V-Log, even video | We found no layered compositing, blend modes, soft-proofing or anamorphic desqueeze on its project page. Optional paid cloud |
| [darktable](https://www.darktable.org/) 5.6 | Deep RAW developing, drawn and parametric masks, optional local AI masks, denoise and upscale | Not a layered pixel editor |
| [digiKam](https://www.digikam.org/) 9 | Mature open-source photo management: tags, faces, search, geolocation | Its image editor isn't a layered one |
| [GIMP](https://www.gimp.org/) 3.2 | Layers, link layers, vector layers, non-destructive filters | No catalogue; RAW goes through another program |
| [Photocraft](https://github.com/storytold/photocraft) (MIT / Apache-2.0) | Open-source layers, adjustment layers, styles, CMYK, RPM and AppImage. Early alpha by its own description | No catalogue mentioned |
| Affinity (free, closed) | Polished photo, vector and layout tools. A Linux version is confirmed, with no date | Needs a Canva account; no catalogue |

## Where we can be different

1. **One history from RAW to layers.** Hard, and it's the reason to do this.
2. **Hybrid shooters:** V-Log stills, anamorphic lenses, and colour that matches Phosphor Film.
3. **Rocky, RHEL and Fedora first**, with a tested RPM.
4. **Strictly local.** No cloud tier to steer you toward, and model licences shown before use.

## Where we aren't

- **AI masking and denoising are not a difference.** Others ship them today. For us they're catching up.
- **A long feature list isn't one either.** Finished beats listed.
- We're younger and smaller than every project above, and have no masks, layers or catalogue yet.

If you need to deliver work today, use darktable, digiKam and GIMP together. They're excellent.
