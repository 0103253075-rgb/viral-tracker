import streamlit as st
import requests
import pandas as pd

st.set_page_config(page_title="Viral Outlier Tracker (IG Only)", page_icon="📈", layout="wide")

st.title("📈 Instagram Viral Tracker")
st.write("Track your competitors on Instagram and automatically spot Reels that are performing significantly better than their average.")

with st.sidebar:
    st.header("🔑 Step 1: Connect API")
    st.markdown("""
    Because this is a free community tool, you need to bring your own free API key.
    
    1. Go to RapidAPI.com and search for **'Instagram Scraper Stable API'** (by RockSolid APIs).
    2. Create a free account and click **Subscribe** to the free Basic tier.
    3. Click on any Endpoint on the left sidebar, and copy your `X-RapidAPI-Key` from the Header Parameters.
    """)
    ig_api_key = st.text_input("RapidAPI Key (Required)", value="", type="password", placeholder="e.g. 5359055e19msh...")
    
    if not ig_api_key:
        st.warning("⚠️ Please paste your API key above to start scanning.")
    
    st.markdown("---")
    st.header("🎯 Tracking List")
    ig_usernames = st.text_area("IG Usernames (One per line)", value="", placeholder="creator_name1\ncreator_name2")
    
    st.markdown("---")
    st.header("⚙️ Settings")
    multiplier = st.slider("Outlier Multiplier (x Average Likes)", min_value=1.5, max_value=5.0, value=2.0, step=0.5)

def get_ig_videos(username, api_key):
    url = "https://instagram-scraper-stable-api.p.rapidapi.com/get_ig_user_posts.php"
    
    headers = {
        "x-rapidapi-key": api_key,
        "x-rapidapi-host": "instagram-scraper-stable-api.p.rapidapi.com",
        "Content-Type": "application/x-www-form-urlencoded"
    }
    
    # We will pass both just in case, based on standard rapidapi formats
    payload = {"username_or_url": username, "username": username}
    
    res = requests.post(url, headers=headers, data=payload)
    
    if res.status_code != 200:
        st.error(f"Failed to fetch {username}. Status: {res.status_code}. Msg: {res.text}")
        return []
        
    data = res.json()
    
    # Debug helper: if we don't know the exact schema, let's try to extract items
    # Typically it's data['data'] or data['items'] or data['reels'] or data['posts']
    items = data.get('data', data.get('items', data.get('reels', data.get('posts', []))))
    
    # Sometimes it's nested in user -> edge_owner_to_timeline_media -> edges
    if not items and 'graphql' in data:
        try:
            items = data['graphql']['user']['edge_owner_to_timeline_media']['edges']
        except:
            pass
            
    # If we STILL didn't find items, let's dump it so we can see the schema
    if not items and isinstance(data, dict):
        # We will just iterate through dictionary to find a list
        for k, v in data.items():
            if isinstance(v, list) and len(v) > 0:
                items = v
                break
                
    if not items:
        st.warning(f"Could not parse the video list for {username}. The API might have returned an unexpected format. Here are the keys: {list(data.keys())}")
        return []

    videos = []
    for item in items:
        # RapidAPI responses differ slightly, we'll check common keys for views/plays
        node = item.get('node', item) # sometimes it's wrapped in 'node'
        
        likes = node.get('like_count', 0)
        code = node.get('shortcode', node.get('code', node.get('id', '')))
        comments = node.get('comment_count', 0)
        
        # RapidAPI often returns 3 or -1 for reels where the creator has "Hidden" the like count.
        # To prevent these from ruining our Average calculation, we filter out anything under 5 likes.
        if likes is not None and int(likes) > 5:
            videos.append({
                'title': f"Reel ({code})",
                'url': f"https://instagram.com/reel/{code}/" if code else "N/A",
                'likes': int(likes),
                'comments': int(comments) if comments else 0,
                'published': "Recent"
            })
            
    if not items:
        st.error(f"Debug: The API returned 200 OK, but 'items' was completely empty! Here is the raw API response:")
        st.json(data)
        
    if not videos and items:
        st.error(f"Debug: We got {len(items)} items, but couldn't find the 'like_count' data inside them! Here is what one item looks like:")
        st.json(items[0])
        
    return videos

def process_outliers(name, videos, multiplier_threshold):
    if not videos:
        return None, None
        
    df = pd.DataFrame(videos)
    if len(df) < 3:
        return None, None
        
    avg_likes = df['likes'].median()
    
    outliers = []
    all_data = []
    
    for _, row in df.iterrows():
        ratio = row['likes'] / avg_likes if avg_likes > 0 else 0
        data_row = {
            'Creator': name,
            'URL': row['url'],
            'Likes': f"{row['likes']:,}",
            'Comments': f"{row['comments']:,}",
            'Avg Likes': f"{int(avg_likes):,}",
            'Multiplier': f"{ratio:.1f}x",
            'RawMultiplier': ratio
        }
        all_data.append(data_row)
        
        if row['likes'] > (avg_likes * multiplier_threshold) and row['likes'] > 100:
            outliers.append(data_row)
            
    return outliers, all_data

if st.button("🚀 Scan IG Competitors", type="primary", use_container_width=True):
    all_outliers = []
    all_scanned = []
    
    if not ig_api_key:
        st.error("❌ Please enter your RapidAPI Key in the sidebar first!")
        st.stop()
        
    if not ig_usernames.strip():
        st.error("❌ Please type at least one IG username to track in the sidebar!")
        st.stop()
        
    with st.spinner("Scraping Instagram..."):
        if ig_usernames.strip():
            for username in ig_usernames.split('\n'):
                username = username.strip()
                # Clean up URL if they pasted a full URL
                if "instagram.com" in username:
                    username = username.split("instagram.com/")[1].strip("/")
                    
                if username:
                    try:
                        videos = get_ig_videos(username, ig_api_key)
                        outliers, scanned = process_outliers(username, videos, multiplier)
                        if outliers:
                            all_outliers.extend(outliers)
                        if scanned:
                            all_scanned.extend(scanned)
                    except Exception as e:
                        st.error(f"Error checking {username}: {e}")
                        
    if all_outliers:
        st.success("🚨 Found Viral IG Reels!")
        outliers_df = pd.DataFrame(all_outliers)
        outliers_df = outliers_df.sort_values(by="RawMultiplier", ascending=False).head(7)
        outliers_df = outliers_df.drop(columns=["RawMultiplier", "Avg Likes", "Multiplier"])
        st.dataframe(
            outliers_df, 
            use_container_width=True, 
            hide_index=True,
            column_config={
                "URL": st.column_config.LinkColumn("Reel Link", display_text="🔗 Open Reel")
            }
        )
    else:
        st.warning(f"No outliers found matching your threshold.")
        
    if all_scanned:
        st.markdown("---")
        st.subheader("📊 All Recent Reels Scanned")
        scanned_df = pd.DataFrame(all_scanned).drop(columns=["RawMultiplier", "Avg Likes", "Multiplier"])
        st.dataframe(
            scanned_df, 
            use_container_width=True, 
            hide_index=True,
            column_config={
                "URL": st.column_config.LinkColumn("Reel Link", display_text="🔗 Open Reel")
            }
        )
