# KAIRA demo script (about 4 minutes)

Shows: face recognition, the knowledge base, barge-in (talking over KAIRA to interrupt it) and the
camera features.
Run `./start.sh`, stay out of the camera's view until step 1, and speak at a normal volume.

| # | You do / say | KAIRA should | Shows |
|---|---|---|---|
| 1 | Walk into the camera's view and face it. | Say **"Hi Shaurya, how are you?"** unprompted. The preview (top left) is labelled "Shaurya". | Face recognition, greeting |
| 2 | "I'm good. Who am I?" | Say you're **Shaurya**, from the camera. | Camera-aware answers |
| 3 | "What is SatDog?" | A quadruped robot dog by the KAIRA team, running on a Jetson with a depth camera and Lidar. | Knowledge base |
| 4 | "Tell me everything about Dr. Shalini Batra's research." Wait about 2 seconds into the answer, then say clearly: **"Stop. Just tell me where she did her PhD."** | Stop mid-sentence, then answer **"Thapar University, in 2012."** | **Barge-in** |
| 5 | "Who is DoSA ma'am?" Let it start, then cut in: **"Actually, how do I contact her?"** | Stop, then answer **dosa@thapar.edu, extension 3039.** | Barge-in, knowledge base |
| 6 | Bring a second person into view (or hold up a photo of Dr. Shalini Batra). Ask **"Who is here right now?"** | Name everyone it recognises, plus "1 person I don't recognise" for a stranger. If Dr. Batra appears, it greets her by name. | Several people |
| 7 | "Can SatDog climb stairs?" | Yes: it's learning to with a reinforcement-learning walking policy. | Knowledge base |
| 8 | "Stop Kaira." | Stops listening. The button returns to "Talk to Kaira". | Ending a conversation |
| 9 | Point at the live preview in the top-left corner, then step out of view. | After about 3 seconds the label changes to "No one in view". Step back in: it shows your name again, with no second greeting (one greeting per person every 5 minutes). | Live camera feed, steady recognition |
| 10 | Scroll down (mouse wheel or Down arrow) to the **Camera Service** page. | The page with four info buttons and the round camera button. | Camera page |
| 11 | Click **About the Team**. Scroll through, then press **Back** (or Esc). | Team photos, full screen. | Team page |
| 12 | Click the round **camera button**. | The photo booth opens: a live preview, a 3-2-1 countdown, the photo in the event frame, a signature pad, then a QR code to download the picture. | Photo booth |
| 13 | Scroll back up (or Up arrow). | Back to KAIRA's face, ready for the next visitor. | |

## Tips
- Interrupt with a full sentence. One-word noises ("hi", "ok") while KAIRA talks are deliberately ignored.
- Stand fully in frame, about an arm's length away; recognition is weakest at the edges of the image.
- Facts KAIRA doesn't have get a polite "I don't know". To show this, ask about something off-topic,
  like the weather.
- If KAIRA cuts itself off, set `KAIRA_BARGE_IN_LEVEL=800` in `.env`. If interrupting takes effort,
  set it to `300`. Restart after changing it.
