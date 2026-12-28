# PowerWise • interactive outage player

Launch demo.py with bash present.sh and select Resident negotiation. The sample opens automatically. Press Play to watch the agents talk, Next to advance one message, or Power on to jump to energy delivery. Drag the slider to inspect each 15-minute block. The battery drops after each powered block.

1. With 150 Wh and 100 W, select One offer in the player. Ahmed rejects 45 minutes. Sara keeps 45. Compare Counteroffers, where Sara releases 15 minutes. The household receives 30 + 60.
2. Set Choose outage to 3. Switch between Counteroffers and Counteroffers with memory. Memory makes Sara hold out after two earlier shortened sessions. Only one resident gets an hour. The player policy changes the animation and its timeline export. The detailed replay follows the same policy.
3. To test another household, open Edit household and change the names, inverter, remaining Wh, minimums and start windows. Save with Run resident simulation. Save household settings saves names and preferences locally. Edit household → choose the JSON → Load settings → Run resident simulation. A loaded case begins with fresh history.
4. On Study replay open Watch the matched negotiation. Pick Rules or CrewAI and Play to follow the archived four-person exchange. These recorded choices come from the matched paper experiment. No model key is required.

Household simulation assumes 100 W devices, one-hour requests and a two-hour horizon. For variable appliance loads open app.py and choose Outage workspace.
