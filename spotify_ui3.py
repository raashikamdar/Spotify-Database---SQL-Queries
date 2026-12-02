import streamlit as st
import pandas as pd
from datetime import datetime
import numpy as np

# ---------- Page config and theme ----------
st.set_page_config(page_title="Spotify Viewer", layout="wide")

st.markdown(
    """
    <style>
    /* page background and text */
    .stApp, .stApp .main, .stApp body {
        background-color: #191414;
        color: white;
    }

    /* Notebook/tab style */
    .stTabs [data-baseweb="tab-list"] button {
        background-color: #121212;
        color: white;
        padding: 8px 18px;
        border-radius: 8px;
        margin-right: 6px;
        border: none;
    }
    .stTabs [data-baseweb="tab-list"] button[aria-selected="true"] {
        background-color: #1DB954;
        color: #000;
    }

    /* Dataframe cells */
    .stDataFrame table {
        color: white;
        background-color: #191414;
    }
    .stDataFrame th {
        color: white;
    }

    /* Streamlit widgets */
    .stSidebar, .stControl {
        background-color: #191414;
    }
    .css-1emrehy.edgvbvh3 {  /* primary button */
        background-color: #1DB954 !important;
        color: #000 !important;
        font-weight: 600;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("🎧 Spotify Database ")


# ---------- Preloaded data (exact values you supplied earlier) ----------
# Users
users = pd.DataFrame([
    (1, 'Alice', 'alice@example.com', 'pass123', 'Free', '17-Jan-2025'),
    (2, 'Bob', 'bob@example.com', 'pass456', 'Premium', '23-Oct-2022'),
    (3, 'Charlie', 'charlie@example.com', 'pass789', 'Student', '02-Jun-2023')
], columns=["UserID","Name","Email","Password","SubscriptionType","JoinDate"])

# Artist
artist = pd.DataFrame([
    (1, 'Taylor Swift', 10000000, 'USA', 9000000),
    (2, 'Ed Sheeran', 8000000, 'UK', 8500000),
    (3, 'Sabrina Carpenter', 3000000, 'USA', 1500000),
    (4, 'K K', 4500000, 'INDIA', 2400000)
], columns=["ArtistID","Name","MonthlyListener","Country","Followers"])

# Album
album = pd.DataFrame([
    (1, '1989', '27-Oct-2014', 1, 'Big Machine'),
    (2, 'Reputation', '10-Nov-2017', 1, 'Big Machine'),
    (3, 'Divide', '03-Mar-2017', 2, 'Asylum'),
    (4, 'Multiply', '20-Jun-2014', 2, 'Asylum'),
    (5, 'Singular: Act I', '09-Nov-2018', 3, 'Hollywood'),
    (6, 'Singular: Act II', '19-Jul-2019', 3, 'Hollywood'),
    (7, 'Bachna Ae Haseeno', '05-Jul-2008', 4, 'Bollywood')
], columns=["AlbumID","Title","ReleaseDate","ArtistID","Label"])

# Song
song = pd.DataFrame([
    (1,1,1,'Shake It Off', 220, 5000000, 'Pop'),
    (2,1,2,'Look What You Made Me Do', 210, 4000000, 'Pop'),
    (3,2,3,'Shape of You', 230, 8000000, 'Pop'),
    (4,2,4,'Sing', 220, 3000000, 'Pop'),
    (5,3,5,'Almost Love', 200, 1500000, 'Pop'),
    (6,3,6,'In My Bed', 210, 1300000, 'Pop'),
    (7,1,1,'Blank Space', 230, 4500000, 'Pop'),
    (8,1,2,'Delicate', 220, 3800000, 'Pop'),
    (9,2,3,'Perfect', 240, 6000000, 'Pop'),
    (10,2,4,'Photograph', 230, 4000000, 'Pop'),
    (11,4,7,'Khuda Jaane', 310, 780000000, 'Bollywood'),
    (12,4,None,'Ankhon Mein Teri', 420, 54000000, 'Bollywood')
], columns=["SongID","ArtistID","AlbumID","Title","Duration","Streams","Genre"])

# Playlist
playlist = pd.DataFrame([
    (1, 'Liked Songs', '01-Sep-2024', 1),
    (2, 'Road Trip Jams', '15-Oct-2025', 1),
    (3, 'Workout Mix', '20-Aug-2025', 2),
    (4, 'Chill Study', '18-Jun-2025', 3),
    (5, 'Bolly Favs', '27-Mar-2025', 2)
], columns=["PlaylistID","Name","CreatedDate","UserID"])

# Subscription
subscription = pd.DataFrame([
    (1, 'Free', 0, 'Permanent'),
    (2, 'Premium', 9.99, 'Monthly'),
    (3, 'Family', 14.99, 'Monthly'),
    (4, 'Student', 4.99, 'Monthly'),
    (5, 'Premium', 99.99, 'Annually')
], columns=["SubscriptionID","Type","Price","Validity"])

# Podcast
podcast = pd.DataFrame([
    (1, 'The Mind of Raj Shamani', 'Raj Shamani', 'Entrepreneurship'),
    (2, 'BeerBiceps Podcast', 'Ranveer ALhabadia', 'Lifestyle & Motivation'),
    (3, 'Rotten Mango', 'Stephanie Soo.', 'True Crime'),
    (4, 'The Desi Crime podcast', 'Aryaan Mishra and Aishwarya Singh', 'True Crime'),
    (5, 'History Unboxed', 'Dr. Adams', 'History'),
    (6, 'Murder With My Husband', 'Payton and Garret', 'True Crime')
], columns=["PodcastID","Title","Host","Category"])

# Episode
episode = pd.DataFrame([
    (201, 1, 'Habits of High Performers', '20-Oct-2025', 3000),
    (202, 2, 'Mastering Discipline', '25-Oct-2025', 4500),
    (203, 3, 'The Case of the Missing Heiress', '27-Oct-2025', 5400),
    (204, 4, 'Delhi Double Murder', '26-Oct-2025', 4800),
    (205, 5, 'The Fall of the Roman Empire', '15-Sep-2025', 3600),
    (206, 6, 'Unsolved Mystery in Ohio', '18-Oct-2025', 4000)
], columns=["EpisodeID","PodcastID","Title","ReleaseDate","Duration"])

# ---------- Small formatting helpers ----------
def safe_display(df):
    # convert None to blank for nicer display and keep types simple
    df_disp = df.copy()
    df_disp = df_disp.replace({None: ""})
    return df_disp

# ---------- Tabs (different dashboards) ----------
tabs = st.tabs([
    "Users",
    "Artist",
    "Album",
    "Song",
    "Playlist",
    "Subscription",
    "Podcast",
    "Episode"
])

with tabs[0]:
    st.header("Users")
    st.dataframe(safe_display(users).astype(str), use_container_width=True)

with tabs[1]:
    st.header("Artist")
    st.dataframe(safe_display(artist).astype(str), use_container_width=True)

with tabs[2]:
    st.header("Album")
    st.dataframe(safe_display(album).astype(str), use_container_width=True)

with tabs[3]:
    st.header("Song")
    # ensure AlbumID displays blank if None
    st.dataframe(safe_display(song).astype(str), use_container_width=True)

with tabs[4]:
    st.header("Playlist")
    st.dataframe(safe_display(playlist).astype(str), use_container_width=True)

with tabs[5]:
    st.header("Subscription")
    st.dataframe(safe_display(subscription).astype(str), use_container_width=True)

with tabs[6]:
    st.header("Podcast")
    st.dataframe(safe_display(podcast).astype(str), use_container_width=True)

with tabs[7]:
    st.header("Episode")
    st.dataframe(safe_display(episode).astype(str), use_container_width=True)

st.markdown("---")
