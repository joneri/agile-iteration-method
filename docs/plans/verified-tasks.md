# Verifierade uppdrag under en Story

Den 2 januari 2027 testades `EPIC-VERIFIED-TASKS` lokalt i AIM.
`US-TASK-QUEUE` omfattar fördelning och beroenden, `US-TASK-RECOVERY`
omtag och återstart och `US-TASK-SCALE` uppdelning och simulering.

## Vad händer om agenten slutar direkt?

I ett kontrollfall fick en simulerad agent alla 96 kontroller i ett enda
uppdrag. När den rapporterade ett tidigt avslut utan resultat räknade AIM
**0 av 96** som verifierade. Efter ett bekräftat stopp kan kön lämna ut
uppdraget på nytt om både försöksplanen och budgeten medger det. I det här
kontrollfallet fanns bara ett försök, så AIM begärde ett nytt beslut. Om kontakten
bryts behåller kön platsen tills värden har bekräftat vad som hände. Det förhindrar två samtidiga skrivare.

## Resultat från den paketerade versionen

Varje rad visar en körning. Fyra uppdrag testar en separat struktur med
två oberoende starter och två efterföljande uppdrag. Övriga storlekar delar
upp samma 96 kontroller på olika djup. Alla åtta körningar klarade slutprovet
efter eventuella omtag. Ingen anropade en modell.

| Uppdrag | Inlagda fel | Kontroller godkända | Starter | Max reserverade platser | Omtag | Profilbyten | Underkända slutprov | Simulerade enheter |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 4 | Nej | 4/4 | 4 | 2 | 0 | 0 | 0 | 9 |
| 4 | Ja | 4/4 | 8 | 2 | 4 | 1 | 1 | 17 |
| 1 | Nej | 96/96 | 1 | 1 | 0 | 0 | 0 | 3 |
| 6 | Nej | 96/96 | 6 | 4 | 0 | 0 | 0 | 13 |
| 24 | Nej | 96/96 | 24 | 4 | 0 | 0 | 0 | 49 |
| 24 | Ja | 96/96 | 27 | 4 | 3 | 1 | 1 | 55 |
| 96 | Nej | 96/96 | 96 | 4 | 0 | 0 | 0 | 193 |
| 96 | Ja | 96/96 | 102 | 4 | 6 | 1 | 1 | 205 |

Första uppdraget avbröts, gav därefter fel värde och lyckades på tredje
försöket med en annan simulerad profil. Det andra uppdraget saknade en
radbrytning. Värdet var rätt lokalt men slutprovet upptäckte felet när
filerna slogs ihop. I fallet med 96 uppdrag körde AIM då om den berörda
kedjans fyra uppdrag. De andra 92 behöll sina godkännanden.

Varje simulerad start, delgranskning och slutgranskning kostade en påhittad
enhet oavsett arbetsmängd. Värdena testar bokföringen. De ger ingen prognos
för credits eller hur stora uppdrag en viss modell klarar. Den frågan kräver
separat kalibrering. En värd för riktiga agenter måste isolera sessioner,
bekräfta identiteter och observationer samt hantera den gemensamma budgeten.

## Upprepa lokalt från projektroten

```sh
echo '{"action":"simulate","size":96,"faults":true}' | python3 skills/agile-iteration-method/scripts/aim_orchestrate.py tasks
PYTHONPATH=tests:scripts python3 -m unittest test_aim_task_queue
```

Se [körinstruktionerna](../workflow/model-pools.md#run-independent-assignments-under-one-story)
och [testfallen](../../tests/test_aim_task_queue.py).
