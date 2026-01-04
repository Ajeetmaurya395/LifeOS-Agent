import speech_recognition as sr

def listen_to_user():
    # 1. Create a Recognizer (The thing that listens)
    recognizer = sr.Recognizer()
    
    # 2. Use the Microphone as the source
    with sr.Microphone() as source:
        print("🎤 Listening... (Speak now!)")
        
        # Adjust for background noise (wait 1 second)
        recognizer.adjust_for_ambient_noise(source, duration=1)
        
        # Listen until silence is detected
        try:
            audio = recognizer.listen(source, timeout=5)
            print("✅ Audio captured. Processing...")
            
            # 3. Convert Sound to Text (using Google's free API for now)
            text = recognizer.recognize_google(audio)
            print(f"You said: '{text}'")
            return text
            
        except sr.UnknownValueError:
            print("❌ I couldn't understand that.")
        except sr.RequestError:
            print("❌ Internet connection failed.")
        except Exception as e:
            print(f"❌ Error: {e}")

if __name__ == "__main__":
    listen_to_user()