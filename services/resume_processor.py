import re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer, CountVectorizer
from sklearn.metrics.pairwise import cosine_similarity, linear_kernel
from sklearn.decomposition import LatentDirichletAllocation
from sklearn.cluster import KMeans
from PyPDF2 import PdfReader
import nltk
from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize
from nltk.stem import WordNetLemmatizer
from collections import Counter
import warnings
warnings.filterwarnings('ignore')

def is_skill_mentioned(text, skill):
    """
    Check if a skill is mentioned in text using word boundary matching
    to avoid partial matches like 'r' matching in 'react'
    """
    if len(skill) <= 1:
        return False
    
    # Create a regex pattern with word boundaries
    # Handle special characters in skill names
    escaped_skill = re.escape(skill)
    pattern = r'\b' + escaped_skill + r'\b'
    
    return bool(re.search(pattern, text, re.IGNORECASE))

# Download required NLTK data
try:
    nltk.download('punkt', quiet=True)
    nltk.download('stopwords', quiet=True)
    nltk.download('wordnet', quiet=True)
    nltk.download('averaged_perceptron_tagger', quiet=True)
except:
    pass

def extract_text_from_pdf(path):
    """
    Extracts all readable text from a PDF file.
    Returns concatenated text of all pages.
    """
    text_pages = []
    try:
        reader = PdfReader(path)
        for page in reader.pages:
            text = page.extract_text()
            if text:
                text_pages.append(text)
    except Exception as e:
        print(f"[ERROR] PDF extraction failed: {e}")
    return "\n".join(text_pages)


def advanced_preprocess_text(text):
    """
    Advanced text preprocessing using NLTK:
    - Tokenization
    - Stop word removal
    - Lemmatization
    - POS tagging for better filtering
    """
    if not text:
        return ""
    
    # Convert to lowercase
    text = text.lower()
    
    # Remove special characters and digits
    text = re.sub(r'[^a-zA-Z\s]', ' ', text)
    
    # Tokenize
    tokens = word_tokenize(text)
    
    # Remove stop words
    stop_words = set(stopwords.words('english'))
    tokens = [token for token in tokens if token not in stop_words and len(token) > 2]
    
    # Lemmatization
    lemmatizer = WordNetLemmatizer()
    tokens = [lemmatizer.lemmatize(token) for token in tokens]
    
    return ' '.join(tokens)


def extract_key_skills(text):
    """
    Extract key skills and technical terms from text
    """
    # Common technical skills and keywords
    tech_skills = [
        'python', 'java', 'javascript', 'react', 'angular', 'vue', 'nodejs', 'django', 'flask',
        'sql', 'mysql', 'postgresql', 'mongodb', 'redis', 'aws', 'azure', 'docker', 'kubernetes',
        'git', 'github', 'gitlab', 'jenkins', 'ci/cd', 'agile', 'scrum', 'machine learning',
        'data science', 'artificial intelligence', 'deep learning', 'tensorflow', 'pytorch',
        'pandas', 'numpy', 'scikit-learn', 'matplotlib', 'seaborn', 'jupyter', 'tableau',
        'power bi', 'excel', 'vba', 'r', 'sas', 'spss', 'hadoop', 'spark', 'kafka',
        'microservices', 'api', 'rest', 'graphql', 'json', 'xml', 'html', 'css', 'bootstrap',
        'php', 'laravel', 'symfony', 'ruby', 'rails', 'go', 'rust', 'c++', 'c#', '.net',
        'spring', 'hibernate', 'jpa', 'jdbc', 'junit', 'mockito', 'maven', 'gradle',
        'linux', 'unix', 'bash', 'shell', 'powershell', 'ansible', 'terraform',
        'elasticsearch', 'kibana', 'logstash', 'prometheus', 'grafana', 'splunk'
    ]
    
    text_lower = text.lower()
    found_skills = [skill for skill in tech_skills if skill in text_lower]
    return found_skills


def calculate_tfidf_similarity(resume_text, jd_text):
    """
    Calculate TF-IDF based cosine similarity
    """
    try:
        # Preprocess texts
        resume_processed = advanced_preprocess_text(resume_text)
        jd_processed = advanced_preprocess_text(jd_text)
        
        if not resume_processed or not jd_processed:
            return 0.0
        
        # Create TF-IDF vectors
        vectorizer = TfidfVectorizer(
            max_features=5000,
            ngram_range=(1, 2),  # Include bigrams
            min_df=1,
            max_df=0.95
        )
        
        tfidf_matrix = vectorizer.fit_transform([jd_processed, resume_processed])
        
        # Calculate cosine similarity
        similarity = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
        
        return float(similarity)
    
    except Exception as e:
        print(f"[ERROR] TF-IDF calculation failed: {e}")
        return 0.0


def calculate_keyword_match_score(resume_text, jd_text):
    """
    Calculate weighted keyword matching score
    """
    try:
        # Extract skills from both texts
        resume_skills = extract_key_skills(resume_text)
        jd_skills = extract_key_skills(jd_text)
        
        if not jd_skills:
            return 0.0
        
        # Calculate match ratio
        matched_skills = set(resume_skills).intersection(set(jd_skills))
        match_ratio = len(matched_skills) / len(jd_skills)
        
        # Weight by skill importance (more matches = higher weight)
        weight_factor = min(1.0, len(matched_skills) / 5.0)  # Cap at 5 skills
        
        return match_ratio * weight_factor
    
    except Exception as e:
        print(f"[ERROR] Keyword matching failed: {e}")
        return 0.0


def calculate_experience_score(resume_text, jd_text):
    """
    Calculate experience level matching score
    """
    try:
        # Look for experience indicators
        experience_keywords = [
            'years', 'experience', 'senior', 'junior', 'lead', 'manager', 'director',
            'architect', 'engineer', 'developer', 'analyst', 'consultant', 'specialist'
        ]
        
        resume_lower = resume_text.lower()
        jd_lower = jd_text.lower()
        
        # Count experience-related terms
        resume_exp_count = sum(1 for keyword in experience_keywords if keyword in resume_lower)
        jd_exp_count = sum(1 for keyword in experience_keywords if keyword in jd_lower)
        
        if jd_exp_count == 0:
            return 0.5  # Neutral score if no experience requirements
        
        # Calculate experience alignment
        exp_ratio = min(1.0, resume_exp_count / jd_exp_count)
        return exp_ratio
    
    except Exception as e:
        print(f"[ERROR] Experience scoring failed: {e}")
        return 0.5


def calculate_education_score(resume_text, jd_text):
    """
    Calculate education level matching score
    """
    try:
        # Education keywords
        education_keywords = [
            'bachelor', 'master', 'phd', 'doctorate', 'degree', 'diploma', 'certification',
            'university', 'college', 'institute', 'bsc', 'msc', 'mba', 'mca', 'btech', 'mtech'
        ]
        
        resume_lower = resume_text.lower()
        jd_lower = jd_text.lower()
        
        # Count education-related terms
        resume_edu_count = sum(1 for keyword in education_keywords if keyword in resume_lower)
        jd_edu_count = sum(1 for keyword in education_keywords if keyword in jd_lower)
        
        if jd_edu_count == 0:
            return 0.5  # Neutral score if no education requirements
        
        # Calculate education alignment
        edu_ratio = min(1.0, resume_edu_count / jd_edu_count)
        return edu_ratio
    
    except Exception as e:
        print(f"[ERROR] Education scoring failed: {e}")
        return 0.5


def analyze_resume_details(resume_text, jd_text):
    """
    Detailed resume analysis that provides:
    - What skills/requirements are present in the resume
    - What skills/requirements are missing
    - Detailed breakdown by category
    """
    try:
        if not resume_text or not jd_text:
            return {
                'present': [],
                'missing': [],
                'categories': {}
            }
        
        resume_lower = resume_text.lower()
        jd_lower = jd_text.lower()
        
        # Define comprehensive skill keywords
        all_skills = [
            # Programming Languages
            'python', 'java', 'javascript', 'c++', 'c#', 'php', 'ruby', 'go', 'rust', 'swift', 'kotlin', 'typescript', 'r programming', 'r language', 'matlab', 'scala', 'perl', 'shell', 'bash', 'powershell',
            # Web Development
            'html', 'css', 'react', 'angular', 'vue', 'node.js', 'express', 'django', 'flask', 'spring', 'laravel', 'asp.net', 'jquery', 'bootstrap', 'sass', 'less', 'webpack', 'gulp',
            # Databases
            'mysql', 'postgresql', 'mongodb', 'redis', 'oracle', 'sqlite', 'mariadb', 'cassandra', 'elasticsearch', 'dynamodb', 'firebase', 'sql server',
            # Cloud Platforms
            'aws', 'azure', 'gcp', 'google cloud', 'amazon web services', 'microsoft azure', 'heroku', 'digitalocean', 'linode',
            # DevOps
            'docker', 'kubernetes', 'jenkins', 'git', 'ci/cd', 'terraform', 'ansible', 'chef', 'puppet', 'vagrant', 'nginx', 'apache',
            # Mobile Development
            'android', 'ios', 'react native', 'flutter', 'xamarin', 'ionic', 'cordova', 'phonegap',
            # Data Science
            'machine learning', 'deep learning', 'tensorflow', 'pytorch', 'scikit-learn', 'pandas', 'numpy', 'matplotlib', 'seaborn', 'jupyter', 'spark', 'hadoop',
            # Testing
            'unit testing', 'integration testing', 'selenium', 'cypress', 'jest', 'mocha', 'chai', 'pytest', 'junit', 'testng',
            # Soft Skills
            'communication', 'presentation', 'public speaking', 'writing', 'documentation', 'collaboration', 'teamwork', 'leadership', 'management', 'mentoring', 'coaching', 'project management', 'agile', 'scrum', 'kanban', 'problem solving', 'analytical', 'critical thinking', 'debugging', 'troubleshooting', 'optimization', 'adaptability', 'flexibility', 'learning', 'continuous improvement', 'innovation', 'creativity',
            # Experience & Education
            'entry level', 'junior', 'mid level', 'senior', 'lead', 'principal', 'architect', 'director', 'manager', 'years of experience', 'bachelor', 'master', 'phd', 'degree', 'diploma', 'certification', 'certificate', 'bachelor\'s', 'master\'s', 'doctorate',
            # Industries
            'fintech', 'healthcare', 'e-commerce', 'gaming', 'education', 'finance', 'banking', 'insurance', 'retail', 'manufacturing', 'automotive', 'aerospace',
            # Tools & Technologies
            'visual studio', 'intellij', 'eclipse', 'vscode', 'sublime', 'atom', 'vim', 'emacs', 'github', 'gitlab', 'bitbucket', 'svn', 'mercurial', 'jira', 'trello', 'asana', 'monday.com', 'confluence', 'notion', 'slack', 'teams', 'grafana', 'prometheus', 'new relic', 'datadog', 'splunk', 'elk stack', 'kibana'
        ]
        
        present_items = []
        missing_items = []
        
        # Process all skills
        for skill in all_skills:
            # Skip single character keywords to avoid false matches
            if len(skill) <= 1:
                continue
            
            # Only count skills that are actually mentioned in the job description
            if is_skill_mentioned(jd_lower, skill):
                if is_skill_mentioned(resume_lower, skill):
                    present_items.append(skill)
                else:
                    missing_items.append(skill)
        
        # Extract specific requirements from job description
        jd_requirements = extract_requirements_from_jd(jd_text)
        resume_requirements = extract_requirements_from_resume(resume_text)
        
        return {
            'present': present_items,
            'missing': missing_items,
            'jd_requirements': jd_requirements,
            'resume_requirements': resume_requirements,
            'summary': {
                'total_present': len(present_items),
                'total_missing': len(missing_items),
                'match_percentage': round((len(present_items) / (len(present_items) + len(missing_items))) * 100, 2) if (len(present_items) + len(missing_items)) > 0 else 0
            }
        }
    
    except Exception as e:
        print(f"[ERROR] Detailed analysis failed: {e}")
        return {
            'present': [],
            'missing': [],
            'error': str(e)
        }


def extract_requirements_from_jd(jd_text):
    """Extract specific requirements from job description"""
    try:
        requirements = []
        jd_lower = jd_text.lower()
        
        # Look for common requirement patterns
        requirement_patterns = [
            r'(\d+)\+?\s*years?\s*(?:of\s*)?(?:experience|exp)',
            r'(?:bachelor|master|phd|degree|diploma|certification)',
            r'(?:required|must have|should have|preferred)',
            r'(?:proficient|expert|advanced|intermediate|beginner)',
            r'(?:knowledge|experience|skills?)\s*(?:in|with|of)'
        ]
        
        for pattern in requirement_patterns:
            matches = re.findall(pattern, jd_lower)
            requirements.extend(matches)
        
        return list(set(requirements))
    
    except Exception as e:
        print(f"[ERROR] JD requirements extraction failed: {e}")
        return []


def extract_requirements_from_resume(resume_text):
    """Extract specific qualifications from resume"""
    try:
        qualifications = []
        resume_lower = resume_text.lower()
        
        # Look for qualification patterns
        qualification_patterns = [
            r'(\d+)\+?\s*years?\s*(?:of\s*)?(?:experience|exp)',
            r'(?:bachelor|master|phd|degree|diploma|certification)',
            r'(?:proficient|expert|advanced|intermediate|beginner)',
            r'(?:knowledge|experience|skills?)\s*(?:in|with|of)'
        ]
        
        for pattern in qualification_patterns:
            matches = re.findall(pattern, resume_lower)
            qualifications.extend(matches)
        
        return list(set(qualifications))
    
    except Exception as e:
        print(f"[ERROR] Resume qualifications extraction failed: {e}")
        return []


def score_resume_advanced(resume_text, jd_text):
    """
    Advanced resume scoring using multiple ML techniques:
    - TF-IDF cosine similarity
    - Keyword matching with weights
    - Experience level matching
    - Education level matching
    - Text structure analysis
    """
    try:
        if not resume_text or not jd_text:
            return 0.0, "No text available for comparison."
        
        # Calculate individual scores
        tfidf_score = calculate_tfidf_similarity(resume_text, jd_text)
        keyword_score = calculate_keyword_match_score(resume_text, jd_text)
        experience_score = calculate_experience_score(resume_text, jd_text)
        education_score = calculate_education_score(resume_text, jd_text)
        
        # Weighted combination of scores
        weights = {
            'tfidf': 0.1,     
            'keyword': 0.65,    
            'experience': 0.1, 
            'education': 0.15   
        }
        
        # Calculate weighted final score
        final_score = (
            tfidf_score * weights['tfidf'] +
            keyword_score * weights['keyword'] +
            experience_score * weights['experience'] +
            education_score * weights['education']
        )
        
        # Convert to percentage and round
        final_percentage = round(final_score * 100, 2)
        
        # Generate detailed explanation
        explanation = (
            f"Advanced ML Analysis Results:\n"
            f"• Content Similarity (TF-IDF): {tfidf_score:.2%}\n"
            f"• Technical Skills Match: {keyword_score:.2%}\n"
            f"• Experience Level Match: {experience_score:.2%}\n"
            f"• Education Level Match: {education_score:.2%}\n"
            f"• Final Weighted Score: {final_percentage}%"
        )
        
        return final_percentage, explanation
    
    except Exception as e:
        print(f"[ERROR] Advanced scoring failed: {e}")
        return 0.0, f"Error during advanced scoring: {e}"


# Backward compatibility - keep the old function name
def score_resume_simple(resume_text, jd_text):
    """
    Wrapper function for backward compatibility.
    Now uses the advanced scoring algorithm.
    """
    return score_resume_advanced(resume_text, jd_text)
