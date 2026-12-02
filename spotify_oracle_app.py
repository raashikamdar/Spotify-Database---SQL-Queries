# spotify_oracle_app.py
import streamlit as st
import pandas as pd
import oracledb
import datetime
from oracledb import DatabaseError

st.set_page_config(page_title="Spotify (Oracle) DB Viewer", layout="wide")
st.markdown("""
    <style>
        /* Spotify dark theme */
        .stApp, .stApp .main, .stApp body {
            background-color: #191414;
            color: white;
        }
        .stButton>button, .css-18ni7ap.edgvbvh3 {
            background-color: #1DB954 !important;
            color: black !important;
            font-weight: 600;
            border-radius: 8px;
        }
        .stTextInput>div>input, .stDateInput>div>input {
            background-color: #121212 !important;
            color: white !important;
        }
        .stDataFrame > div {
            background-color: #191414 !important;
            color: white !important;
        }
        .stTabs [aria-selected="true"] {
            background-color: #1DB954 !important;
            color: black !important;
        }
        /* make tables nicer */
        .stDataFrame table {
            color: white;
        }
    </style>
""", unsafe_allow_html=True)

st.title("🎧 Spotify Database Viewer (Oracle)")

#
# --- CONNECTION (sidebar)
#
st.sidebar.header("Oracle Connection")
with st.sidebar.form("connect_form"):
    oracle_user = st.text_input("User", value="YOUR_ORACLE_USER")
    oracle_password = st.text_input("Password", type="password", value="YOUR_ORACLE_PASSWORD")
    host = st.text_input("Host", value="localhost")
    port = st.text_input("Port", value="1521")
    service = st.text_input("Service/SID", value="XEPDB1")
    use_thin = st.checkbox("Use thin mode (no Instant Client)", value=True)
    submit_conn = st.form_submit_button("Connect")

conn = None
if submit_conn:
    dsn = f"{host}:{port}/{service}"
    try:
        if use_thin:
            # thin mode connect
            conn = oracledb.connect(user=oracle_user, password=oracle_password, dsn=dsn, mode=oracledb.AUTH_MODE_DEFAULT)
        else:
            # normal connect (may require Oracle client)
            conn = oracledb.connect(user=oracle_user, password=oracle_password, dsn=dsn)
        st.success("Connected to Oracle successfully ✅")
        st.sidebar.success("Connected")
        st.session_state["oracle_conn"] = conn
    except Exception as e:
        st.error(f"Connection failed: {e}")
        st.stop()
else:
    # if already stored in session_state reuse
    if "oracle_conn" in st.session_state:
        conn = st.session_state["oracle_conn"]

if conn is None:
    st.info("Enter Oracle credentials in the left panel and click Connect.")
    st.stop()

cur = conn.cursor()

#
# --- helper functions
#
def table_exists(table_name):
    q = "SELECT COUNT(*) FROM user_tables WHERE table_name = :1"
    cur.execute(q, [table_name.upper()])
    return cur.fetchone()[0] > 0

def table_empty(table_name):
    cur.execute(f"SELECT COUNT(*) FROM {table_name}")
    return cur.fetchone()[0] == 0

def fetch_df(sql, params=None):
    cur.execute(sql) if not params else cur.execute(sql, params)
    rows = cur.fetchall()
    cols = [d[0] for d in cur.description]
    return pd.DataFrame(rows, columns=cols)

#
# --- create tables exactly as provided (if not exists)
#
create_sqls = {
"USERS": """
CREATE TABLE Users (
    UserID NUMBER PRIMARY KEY,
    Name VARCHAR2(100),
    Email VARCHAR2(100) UNIQUE,
    Password VARCHAR2(50),
    SubscriptionType VARCHAR2(20),
    JoinDate DATE Default SYSDATE,
    CONSTRAINT chk_subscription_type CHECK (SubscriptionType IN ('Free', 'Premium', 'Family', 'Student'))
)
""",
"ARTIST": """
CREATE TABLE Artist (
    ArtistID NUMBER PRIMARY KEY,
    Name VARCHAR2(100),
    MonthlyListener NUMBER,
    Country VARCHAR2(50),
    Followers NUMBER
)
""",
"ALBUM": """
CREATE TABLE Album (
    AlbumID NUMBER  PRIMARY KEY,
    Title VARCHAR2(100),
    ReleaseDate DATE,
    ArtistID NUMBER,
    Label VARCHAR2(100),
    FOREIGN KEY (ArtistID) REFERENCES Artist(ArtistID)
)
""",
"SONG": """
CREATE TABLE Song (
    SongID NUMBER PRIMARY KEY,
    ArtistID NUMBER,
    AlbumID NUMBER,
    Title VARCHAR2(100),
    Duration NUMBER,
    Streams NUMBER,
    Genre VARCHAR2(50),
    FOREIGN KEY (ArtistID) REFERENCES Artist(ArtistID),
    FOREIGN KEY (AlbumID) REFERENCES Album(AlbumID)
)
""",
"PLAYLIST": """
CREATE TABLE Playlist (
    PlaylistID NUMBER  PRIMARY KEY,
    Name VARCHAR2(100),
    CreatedDate DATE,
    UserID NUMBER,
    FOREIGN KEY (UserID) REFERENCES Users(UserID)
)
""",
"SUBSCRIPTION": """
CREATE TABLE Subscription (
    SubscriptionID NUMBER PRIMARY KEY,
    Type VARCHAR2(20),
    Price NUMBER,
    Validity VARCHAR2(20),
    CONSTRAINT chk_sub_type CHECK (Type IN ('Free', 'Premium', 'Family', 'Student'))
)
""",
"PODCAST": """
CREATE TABLE Podcast (
    PodcastID NUMBER PRIMARY KEY,
    Title VARCHAR2(100),
    Host VARCHAR2(100),
    Category VARCHAR2(50)
)
""",
"EPISODE": """
CREATE TABLE Episode (
    EpisodeID NUMBER PRIMARY KEY,
    PodcastID NUMBER,
    Title VARCHAR2(100),
    ReleaseDate DATE,
    Duration NUMBER,
    FOREIGN KEY (PodcastID) REFERENCES Podcast(PodcastID)
)
""",
"USER_ARTIST": """
CREATE TABLE User_Artist (
    UserID NUMBER,
    ArtistID NUMBER,
    PRIMARY KEY (UserID, ArtistID),
    FOREIGN KEY (UserID) REFERENCES Users(UserID),
    FOREIGN KEY (ArtistID) REFERENCES Artist(ArtistID)
)
""",
"PLAYLIST_SONG": """
CREATE TABLE Playlist_Song (
    PlaylistID NUMBER,
    SongID NUMBER,
    PRIMARY KEY (PlaylistID, SongID),
    FOREIGN KEY (PlaylistID) REFERENCES Playlist(PlaylistID),
    FOREIGN KEY (SongID) REFERENCES Song(SongID)
)
""",
"USER_PODCAST": """
CREATE TABLE User_Podcast (
    UserID NUMBER,
    PodcastID NUMBER,
    PRIMARY KEY (UserID, PodcastID),
    FOREIGN KEY (UserID) REFERENCES Users(UserID),
    FOREIGN KEY (PodcastID) REFERENCES Podcast(PodcastID)
)
"""
}

# Create tables (order matters because of FKs)
creation_order = ["USERS","ARTIST","ALBUM","SONG","PLAYLIST","SUBSCRIPTION","PODCAST","EPISODE","USER_ARTIST","PLAYLIST_SONG","USER_PODCAST"]
for t in creation_order:
    if not table_exists(t):
        try:
            cur.execute(create_sqls[t])
            conn.commit()
            st.info(f"Created table: {t}")
        except DatabaseError as e:
            st.error(f"Error creating {t}: {e}")
            st.stop()

#
# --- preload data if table empty (exact sample values from your earlier message)
#
# Users
if table_empty("Users"):
    users_data = [
        (1, 'Alice', 'alice@example.com', 'pass123', 'Free', '17-JAN-2025'),
        (2, 'Bob', 'bob@example.com', 'pass456', 'Premium', '23-OCT-2022'),
        (3, 'Charlie', 'charlie@example.com', 'pass789', 'Student', '02-JUN-2023')
    ]
    cur.executemany("""
        INSERT INTO Users (UserID, Name, Email, Password, SubscriptionType, JoinDate)
        VALUES (:1, :2, :3, :4, :5, TO_DATE(:6,'DD-MON-YYYY'))
    """, users_data)
    conn.commit()

# Artist
if table_empty("Artist"):
    artist_data = [
        (1, 'Taylor Swift', 10000000, 'USA', 9000000),
        (2, 'Ed Sheeran', 8000000, 'UK', 8500000),
        (3, 'Sabrina Carpenter', 3000000, 'USA', 1500000),
        (4, 'K K', 4500000, 'INDIA', 2400000)
    ]
    cur.executemany("INSERT INTO Artist (ArtistID, Name, MonthlyListener, Country, Followers) VALUES (:1,:2,:3,:4,:5)", artist_data)
    conn.commit()

# Album
if table_empty("Album"):
    album_data = [
        (1, '1989', '27-OCT-2014', 1, 'Big Machine'),
        (2, 'Reputation', '10-NOV-2017', 1, 'Big Machine'),
        (3, 'Divide', '03-MAR-2017', 2, 'Asylum'),
        (4, 'Multiply', '20-JUN-2014', 2, 'Asylum'),
        (5, 'Singular: Act I', '09-NOV-2018', 3, 'Hollywood'),
        (6, 'Singular: Act II', '19-JUL-2019', 3, 'Hollywood'),
        (7, 'Bachna Ae Haseeno', '05-JUL-2008', 4, 'Bollywood')
    ]
    cur.executemany("INSERT INTO Album (AlbumID, Title, ReleaseDate, ArtistID, Label) VALUES (:1, :2, TO_DATE(:3,'DD-MON-YYYY'), :4, :5)", album_data)
    conn.commit()

# Song
if table_empty("Song"):
    song_data = [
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
    ]
    cur.executemany("INSERT INTO Song (SongID, ArtistID, AlbumID, Title, Duration, Streams, Genre) VALUES (:1,:2,:3,:4,:5,:6,:7)", song_data)
    conn.commit()

# Playlist
if table_empty("Playlist"):
    playlist_data = [
        (1, 'Liked Songs', '01-SEP-2024', 1),
        (2, 'Road Trip Jams', '15-OCT-2025', 1),
        (3, 'Workout Mix', '20-AUG-2025', 2),
        (4, 'Chill Study', '18-JUN-2025', 3),
        (5, 'Bolly Favs', '27-MAR-2025', 2)
    ]
    cur.executemany("INSERT INTO Playlist (PlaylistID, Name, CreatedDate, UserID) VALUES (:1, :2, TO_DATE(:3,'DD-MON-YYYY'), :4)", playlist_data)
    conn.commit()

# Subscription
if table_empty("Subscription"):
    subs_data = [
        (1, 'Free', 0, 'Permanent'),
        (2, 'Premium', 9.99, 'Monthly'),
        (3, 'Family', 14.99, 'Monthly'),
        (4, 'Student', 4.99, 'Monthly'),
        (5, 'Premium', 99.99, 'Annually')
    ]
    cur.executemany("INSERT INTO Subscription (SubscriptionID, Type, Price, Validity) VALUES (:1,:2,:3,:4)", subs_data)
    conn.commit()

# Podcast
if table_empty("Podcast"):
    podcast_data = [
        (1, 'The Mind of Raj Shamani', 'Raj Shamani', 'Entrepreneurship'),
        (2, 'BeerBiceps Podcast', 'Ranveer ALhabadia', 'Lifestyle & Motivation'),
        (3, 'Rotten Mango', 'Stephanie Soo.', 'True Crime'),
        (4, 'The Desi Crime podcast', 'Aryaan Mishra and Aishwarya Singh', 'True Crime'),
        (5, 'History Unboxed', 'Dr. Adams', 'History'),
        (6, 'Murder With My Husband', 'Payton and Garret', 'True Crime')
    ]
    cur.executemany("INSERT INTO Podcast (PodcastID, Title, Host, Category) VALUES (:1,:2,:3,:4)", podcast_data)
    conn.commit()

# Episode
if table_empty("Episode"):
    episode_data = [
        (201, 1, 'Habits of High Performers', '20-OCT-2025', 3000),
        (202, 2, 'Mastering Discipline', '25-OCT-2025', 4500),
        (203, 3, 'The Case of the Missing Heiress', '27-OCT-2025', 5400),
        (204, 4, 'Delhi Double Murder', '26-OCT-2025', 4800),
        (205, 5, 'The Fall of the Roman Empire', '15-SEP-2025', 3600),
        (206, 6, 'Unsolved Mystery in Ohio', '18-OCT-2025', 4000)
    ]
    cur.executemany("INSERT INTO Episode (EpisodeID, PodcastID, Title, ReleaseDate, Duration) VALUES (:1,:2,:3, TO_DATE(:4,'DD-MON-YYYY'), :5)", episode_data)
    conn.commit()

# User_Artist
if table_empty("User_Artist"):
    ua_data = [
        (1, 1),
        (1, 2),
        (2, 2),
        (2, 4),
        (3, 3),
        (3, 1)
    ]
    cur.executemany("INSERT INTO User_Artist (UserID, ArtistID) VALUES (:1,:2)", ua_data)
    conn.commit()

# Playlist_Song
if table_empty("Playlist_Song"):
    ps_data = [
        (1, 1),
        (1, 3),
        (2, 7),
        (2, 4),
        (3, 9),
        (3, 6),
        (5, 11),
        (5, 12)
    ]
    cur.executemany("INSERT INTO Playlist_Song (PlaylistID, SongID) VALUES (:1,:2)", ps_data)
    conn.commit()

# User_Podcast
if table_empty("User_Podcast"):
    up_data = [
        (1, 3),
        (1, 5),
        (2, 1),
        (2, 4),
        (3, 2),
        (3, 6)
    ]
    cur.executemany("INSERT INTO User_Podcast (UserID, PodcastID) VALUES (:1,:2)", up_data)
    conn.commit()

#
# --- UI: display tabs and add forms
#
tabs = st.tabs(["Users","Artist","Album","Song","Playlist","Subscription","Podcast","Episode","User_Artist","Playlist_Song","User_Podcast"])

# Users tab
with tabs[0]:
    st.header("Users")
    df = fetch_df("SELECT * FROM Users ORDER BY UserID")
    st.dataframe(df, use_container_width=True)

    st.subheader("Add User")
    with st.form("add_user"):
        uid = st.number_input("UserID", min_value=1, step=1)
        name = st.text_input("Name")
        email = st.text_input("Email")
        password = st.text_input("Password")
        sub_type = st.selectbox("SubscriptionType", ["Free","Premium","Family","Student"])
        join_date = st.date_input("JoinDate", value=datetime.date.today())
        btn = st.form_submit_button("Insert User")
        if btn:
            try:
                dstr = join_date.strftime("%d-%b-%Y").upper()
                cur.execute("""
                    INSERT INTO Users(UserID, Name, Email, Password, SubscriptionType, JoinDate)
                    VALUES (:1,:2,:3,:4,:5, TO_DATE(:6,'DD-MON-YYYY'))
                """, (uid, name, email, password, sub_type, dstr))
                conn.commit()
                st.success("User inserted")
                st.experimental_rerun()
            except DatabaseError as e:
                st.error(f"Insert failed: {e}")

# Artist
with tabs[1]:
    st.header("Artist")
    st.dataframe(fetch_df("SELECT * FROM Artist ORDER BY ArtistID"), use_container_width=True)
    with st.form("add_artist"):
        aid = st.number_input("ArtistID", min_value=1, step=1, key="a1")
        aname = st.text_input("Name", key="a2")
        mlistener = st.number_input("MonthlyListener", min_value=0, step=1, key="a3")
        country = st.text_input("Country", key="a4")
        followers = st.number_input("Followers", min_value=0, step=1, key="a5")
        if st.form_submit_button("Insert Artist"):
            try:
                cur.execute("INSERT INTO Artist (ArtistID, Name, MonthlyListener, Country, Followers) VALUES (:1,:2,:3,:4,:5)",
                            (aid, aname, mlistener, country, followers))
                conn.commit()
                st.success("Artist inserted")
                st.experimental_rerun()
            except DatabaseError as e:
                st.error(f"Insert failed: {e}")

# Album
with tabs[2]:
    st.header("Album")
    st.dataframe(fetch_df("SELECT * FROM Album ORDER BY AlbumID"), use_container_width=True)
    with st.form("add_album"):
        alid = st.number_input("AlbumID", min_value=1, step=1, key="al1")
        title = st.text_input("Title", key="al2")
        release = st.date_input("ReleaseDate", key="al3")
        artistid = st.number_input("ArtistID", min_value=1, step=1, key="al4")
        label = st.text_input("Label", key="al5")
        if st.form_submit_button("Insert Album"):
            try:
                rstr = release.strftime("%d-%b-%Y").upper()
                cur.execute("INSERT INTO Album (AlbumID, Title, ReleaseDate, ArtistID, Label) VALUES (:1,:2, TO_DATE(:3,'DD-MON-YYYY'), :4, :5)",
                            (alid, title, rstr, artistid, label))
                conn.commit()
                st.success("Album inserted")
                st.experimental_rerun()
            except DatabaseError as e:
                st.error(f"Insert failed: {e}")

# Song
with tabs[3]:
    st.header("Song")
    st.dataframe(fetch_df("SELECT * FROM Song ORDER BY SongID"), use_container_width=True)
    with st.form("add_song"):
        sid = st.number_input("SongID", min_value=1, step=1, key="s1")
        artistid = st.number_input("ArtistID", min_value=1, step=1, key="s2")
        albumid = st.text_input("AlbumID (leave blank for NULL)", key="s3")
        title = st.text_input("Title", key="s4")
        duration = st.number_input("Duration (seconds)", min_value=0, step=1, key="s5")
        streams = st.number_input("Streams", min_value=0, step=1, key="s6")
        genre = st.text_input("Genre", key="s7")
        if st.form_submit_button("Insert Song"):
            try:
                alb = None if albumid.strip() == "" else int(albumid)
                cur.execute("INSERT INTO Song (SongID, ArtistID, AlbumID, Title, Duration, Streams, Genre) VALUES (:1,:2,:3,:4,:5,:6,:7)",
                            (sid, artistid, alb, title, duration, streams, genre))
                conn.commit()
                st.success("Song inserted")
                st.experimental_rerun()
            except DatabaseError as e:
                st.error(f"Insert failed: {e}")

# Playlist
with tabs[4]:
    st.header("Playlist")
    st.dataframe(fetch_df("SELECT * FROM Playlist ORDER BY PlaylistID"), use_container_width=True)
    with st.form("add_playlist"):
        pid = st.number_input("PlaylistID", min_value=1, step=1, key="p1")
        name = st.text_input("Name", key="p2")
        created = st.date_input("CreatedDate", key="p3")
        userid = st.number_input("UserID", min_value=1, step=1, key="p4")
        if st.form_submit_button("Insert Playlist"):
            try:
                dstr = created.strftime("%d-%b-%Y").upper()
                cur.execute("INSERT INTO Playlist (PlaylistID, Name, CreatedDate, UserID) VALUES (:1, :2, TO_DATE(:3,'DD-MON-YYYY'), :4)",
                            (pid, name, dstr, userid))
                conn.commit()
                st.success("Playlist inserted")
                st.experimental_rerun()
            except DatabaseError as e:
                st.error(f"Insert failed: {e}")

# Subscription
with tabs[5]:
    st.header("Subscription")
    st.dataframe(fetch_df("SELECT * FROM Subscription ORDER BY SubscriptionID"), use_container_width=True)
    with st.form("add_sub"):
        sid = st.number_input("SubscriptionID", min_value=1, step=1, key="sub1")
        typ = st.selectbox("Type", ["Free","Premium","Family","Student"], key="sub2")
        price = st.number_input("Price", min_value=0.0, step=0.01, key="sub3")
        validity = st.text_input("Validity", key="sub4")
        if st.form_submit_button("Insert Subscription"):
            try:
                cur.execute("INSERT INTO Subscription (SubscriptionID, Type, Price, Validity) VALUES (:1,:2,:3,:4)",
                            (sid, typ, price, validity))
                conn.commit()
                st.success("Subscription inserted")
                st.experimental_rerun()
            except DatabaseError as e:
                st.error(f"Insert failed: {e}")

# Podcast
with tabs[6]:
    st.header("Podcast")
    st.dataframe(fetch_df("SELECT * FROM Podcast ORDER BY PodcastID"), use_container_width=True)
    with st.form("add_podcast"):
        pid = st.number_input("PodcastID", min_value=1, step=1, key="pod1")
        title = st.text_input("Title", key="pod2")
        host = st.text_input("Host", key="pod3")
        cat = st.text_input("Category", key="pod4")
        if st.form_submit_button("Insert Podcast"):
            try:
                cur.execute("INSERT INTO Podcast (PodcastID, Title, Host, Category) VALUES (:1,:2,:3,:4)",
                            (pid, title, host, cat))
                conn.commit()
                st.success("Podcast inserted")
                st.experimental_rerun()
            except DatabaseError as e:
                st.error(f"Insert failed: {e}")

# Episode
with tabs[7]:
    st.header("Episode")
    st.dataframe(fetch_df("SELECT * FROM Episode ORDER BY EpisodeID"), use_container_width=True)
    with st.form("add_episode"):
        eid = st.number_input("EpisodeID", min_value=1, step=1, key="ep1")
        podcastid = st.number_input("PodcastID", min_value=1, step=1, key="ep2")
        title = st.text_input("Title", key="ep3")
        rel = st.date_input("ReleaseDate", key="ep4")
        duration = st.number_input("Duration (seconds)", min_value=0, step=1, key="ep5")
        if st.form_submit_button("Insert Episode"):
            try:
                dstr = rel.strftime("%d-%b-%Y").upper()
                cur.execute("INSERT INTO Episode (EpisodeID, PodcastID, Title, ReleaseDate, Duration) VALUES (:1,:2,:3, TO_DATE(:4,'DD-MON-YYYY'), :5)",
                            (eid, podcastid, title, dstr, duration))
                conn.commit()
                st.success("Episode inserted")
                st.experimental_rerun()
            except DatabaseError as e:
                st.error(f"Insert failed: {e}")

# User_Artist
with tabs[8]:
    st.header("User_Artist")
    st.dataframe(fetch_df("SELECT * FROM User_Artist ORDER BY UserID, ArtistID"), use_container_width=True)
    with st.form("add_user_artist"):
        uid = st.number_input("UserID", min_value=1, step=1, key="ua1")
        aid = st.number_input("ArtistID", min_value=1, step=1, key="ua2")
        if st.form_submit_button("Insert User_Artist"):
            try:
                cur.execute("INSERT INTO User_Artist (UserID, ArtistID) VALUES (:1,:2)", (uid, aid))
                conn.commit()
                st.success("Inserted")
                st.experimental_rerun()
            except DatabaseError as e:
                st.error(f"Insert failed: {e}")

# Playlist_Song
with tabs[9]:
    st.header("Playlist_Song")
    st.dataframe(fetch_df("SELECT * FROM Playlist_Song ORDER BY PlaylistID, SongID"), use_container_width=True)
    with st.form("add_playlist_song"):
        pid = st.number_input("PlaylistID", min_value=1, step=1, key="ps1")
        sid = st.number_input("SongID", min_value=1, step=1, key="ps2")
        if st.form_submit_button("Insert Playlist_Song"):
            try:
                cur.execute("INSERT INTO Playlist_Song (PlaylistID, SongID) VALUES (:1,:2)", (pid, sid))
                conn.commit()
                st.success("Inserted")
                st.experimental_rerun()
            except DatabaseError as e:
                st.error(f"Insert failed: {e}")

# User_Podcast
with tabs[10]:
    st.header("User_Podcast")
    st.dataframe(fetch_df("SELECT * FROM User_Podcast ORDER BY UserID, PodcastID"), use_container_width=True)
    with st.form("add_user_podcast"):
        uid = st.number_input("UserID", min_value=1, step=1, key="up1")
        pid = st.number_input("PodcastID", min_value=1, step=1, key="up2")
        if st.form_submit_button("Insert User_Podcast"):
            try:
                cur.execute("INSERT INTO User_Podcast (UserID, PodcastID) VALUES (:1,:2)", (uid, pid))
                conn.commit()
                st.success("Inserted")
                st.experimental_rerun()
            except DatabaseError as e:
                st.error(f"Insert failed: {e}")

# End
st.sidebar.markdown("---")
st.sidebar.write("After inserts, changes are committed to Oracle.")
