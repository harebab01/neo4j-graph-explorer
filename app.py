import streamlit as st
from neo4j import GraphDatabase
import pandas as pd
from pyvis.network import Network
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Page configuration
st.set_page_config(
    page_title="Neo4j Knowledge Graph Explorer",
    page_icon="🕸️",
    layout="wide"
)

# Initialize Neo4j connection
@st.cache_resource
def get_neo4j_driver():
    uri = os.getenv("NEO4J_URI")
    username = os.getenv("NEO4J_USERNAME")
    password = os.getenv("NEO4J_PASSWORD")
    return GraphDatabase.driver(uri, auth=(username, password))

# Test connection
try:
    driver = get_neo4j_driver()
    with driver.session() as session:
        result = session.run("MATCH (n) RETURN count(n) as node_count")
        count = result.single()["node_count"]
    st.sidebar.success(f"✅ Connected! {count} nodes found")
except Exception as e:
    st.sidebar.error(f"❌ Connection failed: {e}")
    st.stop()

# Sidebar - Query Interface
st.sidebar.header("🔍 Graph Exploration")

query_type = st.sidebar.selectbox(
    "Select Query Type",
    ["Node Types", "Relationship Types", "Custom Cypher", "Graph Visualization"]
)

# Main content area
st.title("🕸️ Neo4j Knowledge Graph Explorer")
st.markdown("Explore the knowledge graph built with LLM Graph Builder")

if query_type == "Node Types":
    # Show node labels and counts
    with driver.session() as session:
        result = session.run("""
            CALL db.labels() YIELD label
            CALL apoc.cypher.run('MATCH (:`'+label+'`) RETURN count(*) as count', {}) YIELD value
            RETURN label, value.count as count
        """)
        data = [(record["label"], record["count"]) for record in result]
    
    df = pd.DataFrame(data, columns=["Node Type", "Count"])
    st.dataframe(df, use_container_width=True)
    
    # Allow drilling down
    selected_label = st.selectbox("Select node type to explore", df["Node Type"])
    if selected_label:
        with driver.session() as session:
            result = session.run(f"""
                MATCH (n:{selected_label}) 
                RETURN n LIMIT 50
            """)
            nodes_data = [dict(record["n"].items()) for record in result]
        st.json(nodes_data[:5])  # Show first 5

elif query_type == "Relationship Types":
    # Show relationship types
    with driver.session() as session:
        result = session.run("""
            CALL db.relationshipTypes() YIELD relationshipType
            CALL apoc.cypher.run('MATCH ()-[:`'+relationshipType+'`]->() RETURN count(*) as count', {}) YIELD value
            RETURN relationshipType, value.count as count
        """)
        data = [(record["relationshipType"], record["count"]) for record in result]
    
    df = pd.DataFrame(data, columns=["Relationship Type", "Count"])
    st.dataframe(df, use_container_width=True)

elif query_type == "Custom Cypher":
    # Custom query input
    cypher_query = st.text_area(
        "Enter Cypher Query",
        "MATCH (n)-[r]->(m) RETURN n, r, m LIMIT 25",
        height=100
    )
    
    if st.button("Run Query"):
        try:
            with driver.session() as session:
                result = session.run(cypher_query)
                records = [dict(record) for record in result]
                
                if records:
                    st.success(f"Query returned {len(records)} results")
                    st.json(records[:10])  # Limit display
                else:
                    st.info("Query returned no results")
        except Exception as e:
            st.error(f"Query error: {e}")

elif query_type == "Graph Visualization":
    st.subheader("Interactive Graph Visualization")
    
    # Sample visualization query
    viz_query = st.text_input(
        "Visualization Query (limited to 50 nodes)",
        "MATCH (n)-[r]->(m) RETURN n, r, m LIMIT 50"
    )
    
    if st.button("Generate Visualization"):
        with st.spinner("Building visualization..."):
            net = Network(height="600px", width="100%", bgcolor="#222222", font_color="white")
            
            with driver.session() as session:
                result = session.run(viz_query)
                
                nodes_added = set()
                for record in result:
                    # Add nodes
                    for node in [record["n"], record["m"]]:
                        node_id = node.element_id
                        if node_id not in nodes_added:
                            label = list(node.labels)[0] if node.labels else "Unknown"
                            title = str(dict(node).get("name", dict(node).get("id", label)))
                            net.add_node(node_id, label=title, title=str(dict(node)), group=label)
                            nodes_added.add(node_id)
                    
                    # Add relationship
                    rel = record["r"]
                    net.add_edge(
                        record["n"].element_id,
                        record["m"].element_id,
                        title=type(rel).__name__,
                        label=type(rel).__name__
                    )
            
            # Save and display
            net.save_graph("graph.html")
            with open("graph.html", "r", encoding="utf-8") as f:
                html = f.read()
            st.components.v1.html(html, height=600, scrolling=False)

# Footer
st.markdown("---")
st.markdown("Built with Streamlit + Neo4j | Data from LLM Graph Builder")