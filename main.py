import time
import requests
from bs4 import BeautifulSoup
import re
import os
from urllib.parse import urljoin # Para construir URLs de forma segura

# --- Configuración ---
BASE_URL = "http://spurgeon.com.mx/"
OUTPUT_DIR = "sermones_extraidos" # Carpeta donde se guardarán los archivos

# --- Colores para la terminal ---
RED = "\033[38;5;196m"
ORANGE = "\033[38;5;202m"
GREEN = "\033[38;5;46m"
PURPLE = "\033[38;5;129m"
YELLOW = "\033[38;5;226m"
BLUE = "\033[38;5;39m"
BLANCO = "\033[38;5;231m"
RESET = "\033[0m"


def sanitize_filename(name):
    """
    Limpia una cadena para que sea un nombre de archivo válido.
    """
    name = str(name)
    name = re.sub(r'[<>:"/\\|?*]', '_', name)
    name = re.sub(r'\s+', '_', name)
    name = re.sub(r'[^\w._-]', '', name)
    if not name:
        name = "sermon_sin_titulo"
    return name

def scrape_sermon_page(sermon_url, filename_base):
    """
    Extrae la información de una página de sermón individual y la guarda en un archivo.
    Puede manejar dos tipos de estructura: div.sermon[numero] o div.WordSection1.
    """
    try:
        print(f"  Procesando página de sermón: {sermon_url}")
        response = requests.get(sermon_url, timeout=10)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        extracted_content = []

        # --- LÓGICA DE EXTRACCIÓN MEJORADA ---
        # 1. Intentar encontrar el div con la clase 'sermon...'
        sermon_class_pattern = re.compile(r'^sermon\d*$')
        sermon_div = soup.find('div', class_=sermon_class_pattern)
        
        # 2. Si no se encuentra, intentar con la clase 'WordSection1'
        word_section_div = soup.find('div', class_='WordSection1')


        # 3 . Si se encuentra el div 'sermon...' o 'WordSection1', inntentar con la clase 'Section1'
        section1_div = soup.find('div', class_='Section1')

        if sermon_div:
            print(f"    {BLUE}Estrategia de extracción: <div class='sermon...'>{RESET}")
            # Extraer texto de las etiquetas h1-h5
            for i in range(1, 6):
                for header in sermon_div.find_all(f'h{i}'):
                    header_text = header.get_text(strip=True)
                    if header_text:
                        extracted_content.append(header_text)
            
            # Extraer texto adicional (fuera de tablas y Hx)
            temp_div_soup = BeautifulSoup(str(sermon_div), 'html.parser')
            temp_sermon_content_node = temp_div_soup.find('div', class_=sermon_class_pattern)
            
            if temp_sermon_content_node:
                for tag_to_remove in temp_sermon_content_node.find_all(['table'] + [f'h{i}' for i in range(1, 6)]):
                    tag_to_remove.decompose()
                
                other_text = temp_sermon_content_node.get_text(separator='\n', strip=True)
                if other_text:
                    if extracted_content:
                        extracted_content.append("\n--- Contenido Adicional ---")
                    extracted_content.append(other_text)

        elif word_section_div:
            print(f"    {PURPLE}Estrategia de extracción: <div class='WordSection1'>{RESET}")
            # Extraer texto de todas las etiquetas <p> dentro del div
            paragraphs = word_section_div.find_all('p')
            for p in paragraphs:
                p_text = p.get_text(strip=True)
                if p_text:
                    extracted_content.append(p_text)

        elif section1_div:
            print(f"    {PURPLE}Estrategia de extracción: <div class='Section1'>{RESET}")
            # Extraer texto de todas las etiquetas <p> dentro del div
            paragraphs = section1_div.find_all('p')
            for p in paragraphs:
                p_text = p.get_text(strip=True)
                if p_text:
                    extracted_content.append(p_text)
        
        else:
            print(f"    {RED}ADVERTENCIA: No se encontró un div válido ('sermon...' o 'WordSection1') en {sermon_url}{RESET}")
            return

        if not extracted_content:
            print(f"    {ORANGE}ADVERTENCIA: No se extrajo texto de '{sermon_url}'{RESET}")
            return

        # Crear el directorio de salida si no existe
        if not os.path.exists(OUTPUT_DIR):
            os.makedirs(OUTPUT_DIR)
            print(f"Directorio '{OUTPUT_DIR}' creado.")

        # Sanear y construir la ruta del archivo
        file_path = os.path.join(OUTPUT_DIR, sanitize_filename(filename_base) + ".txt")
        
        print(f"    Guardando en: {file_path}")
        with open(file_path, 'w', encoding='utf-8') as f:
            # Unir todo el contenido extraído con dos saltos de línea
            full_text = "\n\n".join(extracted_content)
            # El separador "---" ya tiene saltos de línea, así que se ajusta bien
            full_text = full_text.replace("\n\n\n--- Contenido Adicional ---\n\n", "\n\n--- Contenido Adicional ---\n")
            f.write(full_text)

        print(f"    {GREEN}ÉXITO: Sermón guardado en {file_path}{RESET}")
        time.sleep(1) # Pausa breve entre peticiones

    except requests.exceptions.RequestException as e:
        print(f"    {RED}ERROR al obtener {sermon_url}: {e}{RESET}")
    except Exception as e:
        print(f"    {RED}ERROR inesperado procesando {sermon_url}: {e}{RESET}")

def main():
    """
    Función principal para iniciar el scraping.
    """
    print(f"Iniciando scraping desde: {BASE_URL}")
    
    try:
        index_page_url = urljoin(BASE_URL, "indiceCNPS.html")
        print(f"Obteniendo página principal: {index_page_url}")
        response = requests.get(index_page_url, timeout=10)
        response.raise_for_status()

        soup = BeautifulSoup(response.content, 'html.parser')
        
        sermon_links_found = []
        link_pattern = re.compile(r'sermon\d+\.html$')
        
        print("Buscando enlaces a sermones en la página principal...")
        for link_tag in soup.find_all('a', href=True):
            href_value = link_tag['href']
            if link_pattern.search(href_value):
                link_text = link_tag.get_text(strip=True)
                if not link_text:
                    link_text = f"sermon_{href_value.replace('.html','')}"
                
                full_sermon_url = urljoin(BASE_URL, href_value)
                sermon_links_found.append({'url': full_sermon_url, 'title': link_text})
        
        if not sermon_links_found:
            print(f"{ORANGE}No se encontraron enlaces a sermones que coincidan con el patrón 'sermonX.html'.{RESET}")
            return

        print(f"Se encontraron {YELLOW}{len(sermon_links_found)}{RESET} enlaces a sermones.")
        for sermon_info in sermon_links_found:
            file_name = sanitize_filename(sermon_info['title']) + ".txt"
            file_path = os.path.join(OUTPUT_DIR, file_name)
            
            if os.path.exists(file_path):
                print(f"  El archivo '{file_name}' ya existe. Saltando '{sermon_info['title']}'...")
                continue
            
            print(f"\n{GREEN}Procesando enlace: '{sermon_info['title']}' ({sermon_info['url']}){RESET}")
            scrape_sermon_page(sermon_info['url'], sermon_info['title'])
        
        print(f"\n{BLANCO}--- Scraping completado ---{RESET}")

    except requests.exceptions.RequestException as e:
        print(f"{RED}ERROR: No se pudo obtener la página principal {index_page_url}: {e}{RESET}")
    except Exception as e:
        print(f"{RED}ERROR: Ocurrió un error inesperado en la función main: {e}{RESET}")

if __name__ == "__main__":
    main()

