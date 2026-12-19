
import requests
import streamlit as st
from datetime import datetime

API_URL = "http://localhost:8000"

st.set_page_config(
    page_title="LocalAI",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .block-container {
        max-width: 1100px;
        padding-top: 2rem;
    }
    [data-testid="stSidebar"] {
        border-right: 1px solid rgba(128,128,128,0.2);
    }
</style>
""", unsafe_allow_html=True)


if "messages" not in st.session_state:
    st.session_state.messages = []


def format_size(size):
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


# Sidebar
with st.sidebar:
    st.title("🤖 LocalAI")
    st.caption("Your private AI workspace")

    st.divider()

    st.subheader("System Status")

    try:
        health = requests.get(API_URL, timeout=3)
        if health.ok:
            st.success("API Connected")
        else:
            st.error("API Unavailable")
    except requests.RequestException:
        st.error("API Disconnected")

    st.divider()

    st.subheader("Model")
    st.info("Qwen3 8B")
    st.caption("Running locally through Ollama")

    st.divider()

    # Document upload
    st.subheader("Upload Documents")

    uploaded_files = st.file_uploader(
        "Choose PDF, Word, or text files",
        type=["pdf", "docx", "txt"],
        accept_multiple_files=True
    )

    if st.button("Upload Documents", use_container_width=True):
        if not uploaded_files:
            st.warning("Select at least one document first.")
        else:
            success_count = 0

            for uploaded_file in uploaded_files:
                try:
                    response = requests.post(
                        f"{API_URL}/documents",
                        files={
                            "file": (
                                uploaded_file.name,
                                uploaded_file.getvalue(),
                                uploaded_file.type
                                or "application/octet-stream"
                            )
                        },
                        timeout=60
                    )

                    response.raise_for_status()
                    success_count += 1

                except requests.RequestException as error:
                    st.error(
                        f"Couldn't upload {uploaded_file.name}: {error}"
                    )

            if success_count:
                st.success(f"Uploaded {success_count} document(s).")
                st.rerun()

    st.divider()

    # Document library
    st.subheader("Document Library")

    try:
        response = requests.get(
            f"{API_URL}/documents",
            timeout=5
        )
        response.raise_for_status()
        documents = response.json()

        if not documents:
            st.caption("No documents uploaded yet.")
        else:
            st.caption(f"{len(documents)} document(s)")

            for document in documents:
                with st.expander(document["name"]):
                    st.caption(
                        f"Size: {format_size(document['size'])}"
                    )

                    uploaded_at = datetime.fromisoformat(
                        document["uploaded_at"]
                    )

                    st.caption(
                        f"Uploaded: {uploaded_at.astimezone().strftime('%b %d, %Y %I:%M %p')}"
                    )

                    if st.button(
                        "Delete document",
                        key=f"delete_{document['id']}",
                        use_container_width=True
                    ):
                        try:
                            delete_response = requests.delete(
                                f"{API_URL}/documents/{document['id']}",
                                timeout=10
                            )
                            delete_response.raise_for_status()
                            st.success("Document deleted.")
                            st.rerun()

                        except requests.RequestException as error:
                            st.error(f"Delete failed: {error}")

    except requests.RequestException:
        st.warning("Unable to load document library.")

    st.divider()

    if st.button("Clear conversation", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    st.caption("LocalAI v0.2")


# Main chat area
st.title("Document Assistant")
st.caption("Your private, locally hosted AI workspace.")

if not st.session_state.messages:
    st.markdown("### Welcome! 👋")
    st.write(
        "Upload your documents using the sidebar. "
        "You can currently chat with the AI directly. "
        "Document-based answers are our next milestone."
    )

# Conversation history
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# Chat input
if prompt := st.chat_input("Ask LocalAI anything..."):

    st.session_state.messages.append({
        "role": "user",
        "content": prompt
    })

    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            try:
                response = requests.post(
                    f"{API_URL}/chat",
                    json={"question": prompt},
                    timeout=180
                )

                response.raise_for_status()
                answer = response.json()["answer"]

                st.markdown(answer)

                st.session_state.messages.append({
                    "role": "assistant",
                    "content": answer
                })

            except requests.RequestException as error:
                st.error(f"Unable to contact LocalAI: {error}")
