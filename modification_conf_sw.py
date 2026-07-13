import json
import os
import concurrent.futures
from netmiko import ConnectHandler
from getpass import getpass
from tqdm import tqdm

# Chargement optionnel d'un fichier .env (variables d'environnement locales,
# jamais committées). Si python-dotenv n'est pas installé ou si le fichier
# .env n'existe pas, le script continue normalement et demandera les valeurs
# manquantes en CLI.
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

def ask(prompt, default=None, env_var=None):
    """Demande une valeur en CLI, avec valeur par défaut et surcharge possible par variable d'env."""
    if env_var and os.environ.get(env_var):
        return os.environ[env_var]
    suffix = f" [{default}]" if default is not None else ""
    val = input(f"{prompt}{suffix} : ").strip()
    return val if val else default

# --- 1. CONFIGURATION & COMMANDES ---
# Toutes les valeurs sensibles ou spécifiques à l'environnement sont demandées ici,
# rien n'est stocké en dur dans le script. Chaque valeur peut aussi être fournie
# via une variable d'environnement (pratique pour l'automatisation/CI).
user = input("Username (Admin) : ")
pwd = getpass("Password : ")

radius_key = os.environ.get("RADIUS_KEY") or getpass("Clé partagée RADIUS (RADIUS_KEY) : ")

radius_server_name = ask("Nom du serveur RADIUS (ex: NPS_windows)", default="NPS_windows", env_var="RADIUS_SERVER_NAME")
radius_server_ip = ask("IP du serveur RADIUS", env_var="RADIUS_SERVER_IP")
radius_auth_port = ask("Port auth RADIUS", default="1645", env_var="RADIUS_AUTH_PORT")
radius_acct_port = ask("Port acct RADIUS", default="1646", env_var="RADIUS_ACCT_PORT")

aaa_group_name = ask("Nom du groupe AAA", default="SRV_RADIUS", env_var="AAA_GROUP_NAME")
old_server_private_ip = ask("IP de l'ancien serveur privé à retirer (no server-private)", env_var="OLD_SERVER_PRIVATE_IP")
deadtime = ask("Deadtime (minutes)", default="1", env_var="RADIUS_DEADTIME")

# Bloc de commandes à déployer
CONFIG_COMMANDS = [
    f"radius server {radius_server_name}",
    f" address ipv4 {radius_server_ip} auth-port {radius_auth_port} acct-port {radius_acct_port}",
    f" key {radius_key}",
    "exit",
    f"aaa group server radius {aaa_group_name}",
    f" server name {radius_server_name}",
    f" no server-private {old_server_private_ip}",
    f" deadtime {deadtime}",
    "exit",
]

try:
    with open("inventory.json", "r", encoding="utf-8") as f:
        devices = [d for d in json.load(f) if d["model"] == "ios"]  # On ne cible que Cisco
except Exception as e:
    print(f"Erreur lecture fichier : {e}")
    exit()

# --- 2. FONCTION D'EXÉCUTION ---
def deploy_config(dev):
    """Se connecte, applique la conf et sauvegarde."""
    connection_params = {
        "device_type": "cisco_ios",
        "host": dev["ip"],
        "username": user,
        "password": pwd,
        "secret": pwd,  # Pour le mode enable si nécessaire
        "conn_timeout": 15,
    }

    try:
        with ConnectHandler(**connection_params) as ssh:
            ssh.enable()
            # Envoi du bloc de config
            output = ssh.send_config_set(CONFIG_COMMANDS)

            # Vérification basique : on cherche des erreurs dans l'output
            if "Invalid" in output or "Incomplete" in output or "Error" in output:
                return {"name": dev["name"], "status": "failed", "error": "Erreur syntaxe Cisco"}

            # Sauvegarde
            ssh.send_command("write memory")
            return {"name": dev["name"], "status": "success", "error": None}

    except Exception as e:
        # Nettoyage du message d'erreur pour l'affichage
        err_msg = str(e).splitlines()[0][:50]
        return {"name": dev["name"], "status": "failed", "error": err_msg}

# --- 3. EXÉCUTION MULTI-THREAD ---
print(f"\n🚀 Déploiement RADIUS sur {len(devices)} switchs Cisco...")

results = []
# On limite à 5-10 workers pour ne pas saturer le CPU du serveur NPS ou les liens WAN
with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
    futures = [executor.submit(deploy_config, d) for d in devices]

    for future in tqdm(concurrent.futures.as_completed(futures), total=len(devices), desc="Déploiement", unit="sw"):
        results.append(future.result())

# --- 4. RAPPORT FINAL ---
success = [r for r in results if r["status"] == "success"]
failed = [r for r in results if r["status"] == "failed"]

print("\n" + "="*70)
print(f"✅ DÉPLOIEMENT RÉUSSI ({len(success)})")
print("="*70)
for s in success:
    print(f"  [OK] {s['name']}")

print("\n" + "="*70)
print(f"❌ ÉCHECS / ERREURS ({len(failed)})")
print("="*70)
if failed:
    for f in failed:
        print(f"  [KO] {f['name']:<25} | Cause: {f['error']}")
else:
    print("  Aucun échec détecté.")

print("="*70)
