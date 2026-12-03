"""Replace the project's Groq credential locally without printing it or putting it in argv."""
import getpass
import re
import subprocess

if __name__=="__main__":
    key=getpass.getpass("New Groq key (input hidden): ").strip()
    if not re.fullmatch(r"gsk_[A-Za-z0-9]+",key):raise SystemExit("That value is not a Groq key.")
    service="org.rvce.pome.evidence.groq"
    subprocess.run(["/usr/bin/security","-i"],input=f"add-generic-password -U -s {service} -a groq -w {key}\n",
                   capture_output=True,text=True,check=True)
    check=subprocess.run(["/usr/bin/security","find-generic-password","-s",service,"-a","groq","-w"],
                          capture_output=True,text=True)
    if check.returncode or check.stdout.strip()!=key:raise SystemExit("The new entry could not be verified.")
    print("Saved to the login Keychain. Restart the assistant to use the new key.")
