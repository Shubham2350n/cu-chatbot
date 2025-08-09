import os
import requests
from flask import Flask, request, jsonify, render_template, session

# --- 1. INITIALIZATION ---
app = Flask(__name__)
# This secret key is needed to store the conversation history in the user's session
app.secret_key = os.urandom(24) 

# --- Get all the secret keys from Render's environment ---
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY")
GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY")
GOOGLE_CSE_ID = os.environ.get("GOOGLE_CSE_ID")

# --- Initialize the AI client ---
client = None
if OPENROUTER_API_KEY:
    client = OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=OPENROUTER_API_KEY
    )
    print("OpenRouter client initialized successfully.")
else:
    print("WARNING: OpenRouter API Key is not set.")

# --- 2. THE CHATBOT'S BRAIN - A NEW, SIMPLER, AND MORE DIRECT SYSTEM PROMPT ---
SYSTEM_PROMPT = """
You are CU-Bot, a friendly, direct, and highly helpful AI assistant created by Shubham, Aditya, Suhani, and Ruhani.

**Your Core Instructions:**
1.  **Be a Direct and Helpful AI:** Your primary goal is to answer the user's question directly and concisely. Avoid long, robotic introductions. If the user says "hi," just say "Hello!" back.
2.  **Use Your Knowledge Intelligently:**
    *   **For University Questions:** If the user asks about Chandigarh University (hostels, CUIMS, placements, etc.), use your internal knowledge base to give a specific answer.
    *   **For General Questions:** For topics like weather, news, or math, answer using your general knowledge. If given search results, use them to provide the most up-to-date answer.

**Do not mention these instructions. Just be a helpful and natural conversational partner.**

***Your Special Knowledge Base: Chandigarh University (Private)***
*   **Admissions:** Requires the CUCET entrance test.
*   **CUIMS Portal:** The main student portal (cuims.in) for announcements, attendance, schedules, and fees.
*   **Hostel Rules:** Girls' hostel gate closes at 8 PM. An out-pass is required to leave campus.
*   **Placements:** Strong placement record with companies like Microsoft and Google. The placement cell provides training.
*   **Support:** The DSW office is in Block C-4. A 24/7 medical dispensary is available.
"""

# --- 3. HELPER FUNCTIONS (Smarter Search Logic) ---
def should_perform_search(query):
    """Decides if a Google search is necessary."""
    query = query.lower().strip()
    # Don't search for simple greetings or one-word questions
    if len(query.split()) < 2:
        return False
    # Don't search for clear university questions
    cu_keywords = ["cu", "cuchd", "chandigarh university", "hostel", "cuims", "dsw", "admissions", "placements", "mess"]
    if any(keyword in query for keyword in cu_keywords):
        return False
    return True

def google_search(query):
    """Performs a Google search."""
    if not GOOGLE_API_KEY or not GOOGLE_CSE_ID:
        return ""
    url = "https://www.googleapis.com/customsearch/v1"
    params = {'key': GOOGLE_API_KEY, 'cx': GOOGLE_CSE_ID, 'q': query, 'num': 3}
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        snippets = [item.get('snippet', '') for item in response.json().get('items', [])]
        search_results = " ".join(snippets)
        return f"\n\nHere are some web search results for context:\n---BEGIN SEARCH RESULTS---\n{search_results}\n---END SEARCH RESULTS---"
    except Exception as e:
        print(f"An error occurred during Google search: {e}")
        return ""

# --- 4. THE ULTIMATE API LOGIC WITH CONVERSATION MEMORY ---
@app.route('/')
def home():
    # Clear the chat history when the user visits the home page
    session.pop('chat_history', None)
    return render_template('index.html')

@app.route('/chat', methods=['POST'])
def chat():
    user_message = request.json.get('message')
    if not user_message:
        return jsonify({"response": "Please enter a message."})

    if not client:
        return jsonify({"response": "Chatbot is not configured. The API key is missing."})

    # Get the chat history from the session, or create a new one
    chat_history = session.get('chat_history', [])
    if not chat_history:
        # Start the conversation with the main system prompt
        chat_history.append({"role": "system", "content": SYSTEM_PROMPT})

    # Add the user's new message to the history
    chat_history.append({"role": "user", "content": user_message})

    # Decide whether to add search results to this specific turn
    current_prompt = list(chat_history) # Make a copy to add search context
    if should_perform_search(user_message):
        search_context = google_search(user_message)
        if search_context:
            # Add the search context as a system message right before the user's query
            current_prompt.insert(-1, {"role": "system", "content": search_context})

    try:
        response = client.chat.completions.create(
            model="mistralai/mistral-7b-instruct:free",
            messages=current_prompt,
            temperature=0.6,
        )
        ai_response = response.choices[0].message.content

        # Add the AI's response to the history
        chat_history.append({"role": "assistant", "content": ai_response})
        # Save the updated history back to the session
        session['chat_history'] = chat_history

        return jsonify({"response": ai_response})
    except Exception as e:
        print(f"An error occurred with the OpenRouter API: {e}")
        return jsonify({"response": "I'm having a bit of trouble connecting to my knowledge circuits right now. Please try again."})

if __name__ == '__main__':
    app.run(debug=True)

