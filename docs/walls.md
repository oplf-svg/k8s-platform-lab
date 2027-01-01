# The two walls

**Images.** Where the label `images=known` is, Kubernetes itself lets a pod start only with images that stand in
[a list](../k8s/walls/images.txt), each with its fingerprint and exactly as it is written there. The list is changed by a merge.
Without the list, or when it cannot be looked at, nothing starts.

An image can stand in four places of a pod: a container, one before it, one that joins later and, since Kubernetes 1.35, a volume.
**This wall did not look at volumes until 25 November 2026.** That was found by reading, and not by a try. So the cluster is now
[asked how it describes a pod](../.github/scripts/places.py). It has [516 fields](../k8s/walls/pod.txt) in Kubernetes 1.35, and each was
looked at. A field that does not stand there is an error, whatever it is called. Kubernetes 1.36 has two such fields and 1.37 has 16
more. The newest source of that day has ten more, and one of them is the next place: a seccomp profile out of a registry.

**Connections.** Nothing may talk to anything that is [not named](../k8s/walls/network.yaml).

[All of this is tried](../.github/scripts/walls.sh) in every pull request. Each connection is tried first without the wall and has
to be open, because a way that was never open proves nothing when it is closed.

| Tried | Has to be |
|---|---|
| an image from the list | let through |
| an image that is not on the list | refused |
| an image from the list without its fingerprint | refused |
| an image from the list with another fingerprint | refused |
| another image before the first one | refused |
| another image in a pod that runs | refused |
| another image that joins a pod that runs | refused |
| an image from the list as a volume | let through |
| another image as a volume | refused |
| an image from the list, when there is no list | refused |
| an image from the list, when the list is there again | let through |
| the program to Prometheus | closed |
| the program to the numbers of the front | closed |
| the program to the front | closed |
| the program to the internet | closed |
| the front to the internet | closed |
| the walker to the program | closed |
| the walker to Prometheus | closed |
| the walker to the internet | closed |
| the front to the program | open |
| the front to Prometheus | open |
| the walker to the numbers of the front | open |
| the walker to the cluster | open |

## What is left

- **Whoever can take the label off the namespace, or change the list in the cluster, is past the first wall.** Nothing of ours has
  that right.
- **What hides in the value of a field is not seen.** A driver of a volume could take an image by a value of its own. There is no such
  driver in this cluster, and this is not tried.
- **An image on the list can be started with other words.** The list says what runs, and not what it is told to do.
- **An attestation is not looked at here.** The images on the list are public ones, taken as they are and pinned by their
  fingerprint. Nobody checked who made them. What looks at an attestation when a pod starts comes with the first image of our own.
- **The way to the API of the cluster cannot be closed here.** Kubernetes never closes the way from a pod to the machine that it
  runs on, and in this cluster the API runs on that machine. On a cloud it runs elsewhere. That is not tried yet.
- **In this cluster the second wall is kept by a program that comes with kind,** and when it is away or too busy, it lets everything
  through. On a cloud another one keeps it.
- **Prometheus and the controller are not tried from inside,** because there is no program in them that can open a connection.

## Around the database

In the cluster with the program of webhook-platform there is a database, and only that program and the job that makes the tables
[may reach it](../k8s/real/network.yaml). [This is tried](../.github/scripts/database-walls.sh) in that cluster, in the same way.

| Tried | Has to be |
|---|---|
| the front to the database | closed |
| the walker to the database | closed |
| the database to the internet | closed |
| the database to the front | closed |
| the database to the program | closed |
| a pod of the program to the internet | closed |
| a pod of the program to the database | open |

## Who signed the program

Built, and **not yet run in any cluster**. In the cluster with the program of webhook-platform,
[Sigstore policy-controller](https://docs.sigstore.dev/policy-controller/overview/) is asked about every new pod of `shop` before
the first one of the program. It takes that image only with the
[provenance that GitHub signed](https://docs.github.com/en/actions/concepts/security/artifact-attestations) for it, made by the
workflow `image.yml` of webhook-platform on `main` ([the rule](../k8s/signature/policy.yaml)). It asks the registry, where the
signature lies beside the image, and needs no secret. An image that no rule names is refused. The four other images of `shop`
are let through by name, without a look: the list above holds their fingerprints.

[The try](../.github/scripts/signature.sh) asks the cluster for a pod of the program and has to get no: before there is a rule,
under a second rule that names another signer, and with the way to the registry cut. Done outside of any cluster, with the
tester that policy-controller ships, the rule took the image and the one with another signer did not.

What it does not do, and what it costs:

- A new pod of the program, also one of a rollback, needs `ghcr.io` to answer. Without it the pod is not made.
- [Its walls](../k8s/signature/network.yaml) leave port 443 open to every address: a NetworkPolicy cannot name a host.
- It looks at who built the image, not at what is in it, and not at the pods of `argo-rollouts` or its own.
- Only for the cluster in CI. No cloud has it.
