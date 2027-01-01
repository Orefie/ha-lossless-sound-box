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

## Titre et pochette d'un Echo

Un Echo relié à la box en Bluetooth n'annonce pas son morceau. Avec l'intégration officielle [Alexa Devices](https://www.home-assistant.io/integrations/alexa_devices), la box affiche titre, artiste et pochette, sans réglage. Essayé avec un Echo Show 8 et Amazon Music. Il faut un logiciel de la box postérieur au 1er janvier 2027 ; sinon, rien ne change.
