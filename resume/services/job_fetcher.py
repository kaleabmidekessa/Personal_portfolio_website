import requests
from resume.models import JobOpportunity

def fetch_and_store_jobs():
    url = 'https://remotive.com/api/remote-jobs'
    response = requests.get(url, params = {'category' : 'software-dev'},timeout = 10)
    response.raise_for_status()
    payload = response.json()
    datas = payload.get('jobs', [])
    new_jobs_count = 0
    for data in datas:
        job_url = data.get('url')
        if not job_url:
            continue
        job, created = JobOpportunity.objects.get_or_create(
            url = data.get('url'),
            defaults = {
                'title' : data.get('title', '')[:100],
                'company' : data.get('company_name', '')[:200],
                'description' : data.get('description', ''),
                },
            )
        if created == True:
            new_jobs_count += 1
    return new_jobs_count
      

        
    
