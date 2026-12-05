# Dati delle emoji

Copia locale di `emojibase-data` 15.3.2 (licenza MIT, file `LICENSE` qui accanto), solo l'italiano: la scelta delle emoji
di Plane (libreria `frimousse`) li leggerebbe da cdn.jsdelivr.net a ogni apertura. Atlante non chiama server esterni
(revisore di sicurezza, sessione di pulizia della 0.5): li serve da qui (`packages/blocks/src/emoji-icon-picker/emoji/emoji.tsx`).
Per aggiornarli: copiare `it/data.json` e `it/messages.json` dalla versione di `emojibase-data` installata.
