# LOSSLESS SOUND BOX pour Home Assistant

1. Paramètres → Marketplace (HACS avant Home Assistant 2026.11) : ajouter le dépôt personnalisé `https://github.com/Orefie/ha-lossless-sound-box`, type *Intégration*. Télécharger, puis redémarrer Home Assistant si demandé.
2. Paramètres → Appareils et services → Ajouter une intégration → **LOSSLESS SOUND BOX** : adresse IP de la box.
3. Accepter le code sur l'écran de la box. « LSB » apparaît dans le menu.

## Alexa, par Matter Hub

Alexa ne connaît ni les listes ni les nombres : partager ces interrupteurs.

| Interrupteur | Allumer | Éteindre |
|---|---|---|
| LSB | réveille la box | l'endort |
| LSB Bluetooth | passe sur le Bluetooth | revient à LMS |
| LSB Sortie HDMI, optique, jack, USB | la musique passe sur cette sortie | arrête la musique, si la sortie est en service |

Ne pas partager « Éteindre » et « Redémarrer ».
