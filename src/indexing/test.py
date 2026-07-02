from datetime import datetime
from common.datatypes import DocumentData
from database.chunk_store import read_chunks
from indexing.data_indexer import DataIndexer
from common.embedding_service import EmbeddingService
mock_documents = [
    DocumentData(
        file_path="docs/intro_to_machine_learning.txt",
        content=(
            "Machine learning is a subset of artificial intelligence that enables systems to learn "
            "and improve from experience without being explicitly programmed. It focuses on developing "
            "algorithms that can access data and use it to learn for themselves. "
            "There are three main types of machine learning: supervised learning, unsupervised learning, "
            "and reinforcement learning. In supervised learning, models are trained on labeled datasets. "
            "Unsupervised learning finds hidden patterns in unlabeled data. Reinforcement learning trains "
            "agents to make decisions by rewarding desirable behaviors. "
            "Common applications include image recognition, spam detection, recommendation systems, and "
            "fraud detection. The quality and quantity of training data is often the most critical factor "
            "in determining model performance. Overfitting and underfitting are two fundamental challenges "
            "every machine learning practitioner must address."
        ),
        last_modified_at=datetime(2026, 4, 10, 9, 0),
        metadata = {"a":12},
    ),
    DocumentData(
        file_path="docs/climate_change_overview.txt",
        content=(
            "Climate change refers to long-term shifts in global temperatures and weather patterns. "
            "While some of these changes are natural, since the mid-20th century human activities have "
            "been the dominant driver of climate change. The burning of fossil fuels like coal, oil, and "
            "gas releases greenhouse gases into the atmosphere. "
            "These gases trap heat from the sun and cause the planet's average temperature to rise. "
            "This phenomenon is known as the greenhouse effect. Rising temperatures lead to consequences "
            "such as melting ice caps, rising sea levels, and more frequent extreme weather events. "
            "International agreements like the Paris Agreement aim to limit global warming to 1.5 degrees "
            "Celsius above pre-industrial levels. Achieving this requires a rapid transition to renewable "
            "energy sources such as wind, solar, and hydropower. Individual actions, policy changes, and "
            "technological innovation all play a role in addressing the climate crisis."
        ),
        last_modified_at=datetime(2026, 3, 22, 14, 15),
        metadata = {"a":12},
    ),
    DocumentData(
        file_path="docs/history_of_the_internet.txt",
        content=(
            "The internet traces its origins to ARPANET, a research network created by the United States "
            "Department of Defense in 1969. Initially it connected only a handful of universities and "
            "research institutions. The development of the TCP/IP protocol suite in the 1970s laid the "
            "technical foundation for modern networking. "
            "Tim Berners-Lee invented the World Wide Web in 1989 while working at CERN, making the internet "
            "accessible to the general public. The first web browser, Mosaic, launched in 1993 and triggered "
            "a rapid expansion of online content. By the late 1990s, the dot-com boom saw thousands of "
            "internet-based companies emerge almost overnight. "
            "Today the internet connects over five billion people worldwide. It underpins global commerce, "
            "communication, education, and entertainment. The rise of mobile internet, cloud computing, and "
            "the Internet of Things continues to reshape how humans interact with technology and with each other."
        ),
        last_modified_at=datetime(2026, 2, 14, 11, 30),
        metadata = {"a":12},
    ),
    DocumentData(
        file_path="docs/introduction_to_databases.txt",
        content=(
            "A database is an organized collection of structured information or data, typically stored "
            "electronically in a computer system. Databases are managed by database management systems, "
            "commonly referred to as DBMS. The most widely used type is the relational database, which "
            "organizes data into tables with rows and columns. "
            "Structured Query Language, or SQL, is the standard language for interacting with relational "
            "databases. It allows users to create, read, update, and delete records with precise control. "
            "Popular relational databases include PostgreSQL, MySQL, and SQLite. "
            "NoSQL databases emerged to handle use cases where relational models are a poor fit, such as "
            "storing documents, graphs, or key-value pairs at massive scale. Examples include MongoDB, "
            "Redis, and Cassandra. Choosing between SQL and NoSQL depends on factors like data structure, "
            "scalability requirements, and consistency guarantees. Modern applications often use both."
        ),
        last_modified_at=datetime(2026, 4, 3, 16, 45),
        metadata = {"a":12},
    ),
    DocumentData(
        file_path="docs/basics_of_human_nutrition.txt",
        content=(
            "Nutrition is the process by which the body takes in and uses food substances essential for "
            "growth, energy, and the maintenance of life. The six major classes of nutrients are "
            "carbohydrates, proteins, fats, vitamins, minerals, and water. Each plays a distinct and "
            "critical role in maintaining health. "
            "Carbohydrates are the body's primary energy source and are found in foods like grains, fruits, "
            "and vegetables. Proteins are made up of amino acids and are essential for building and repairing "
            "tissues. Dietary fats support brain function, hormone production, and the absorption of "
            "fat-soluble vitamins. "
            "A balanced diet that provides adequate amounts of all nutrients is the cornerstone of good health. "
            "Malnutrition, which includes both undernutrition and overnutrition, remains a major global health "
            "challenge. Processed foods high in sugar, salt, and saturated fat are associated with increased "
            "risk of chronic diseases such as obesity, diabetes, and cardiovascular disease."
        ),
        last_modified_at=datetime(2026, 1, 19, 8, 20),
        metadata = {"a":12},
    ),
]

def read_chunks_from_db():
    return(read_chunks())


    

#run as python3 -m indexing.test
if __name__ == "__main__":
    #for document in mock_documents:
    #    embedding_service = EmbeddingService()
    #    dataindexer = DataIndexer(embedding_service)
    #    dataindexer.index_data(document)
    output = read_chunks_from_db()
    for doc in output:
        print(doc)