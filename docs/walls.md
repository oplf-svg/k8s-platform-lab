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

**One run** so far (below). In the cluster with the program of webhook-platform,
[Sigstore policy-controller](https://docs.sigstore.dev/policy-controller/overview/) looks once: when a release with a new pod
template comes in, which is when its ReplicaSet is made. It takes the program only with the
[provenance that GitHub signed](https://docs.github.com/en/actions/concepts/security/artifact-attestations) for its image, made
by the workflow `image.yml` of webhook-platform on `main` ([the rule](../k8s/signature/policy.yaml)). It asks the registry,
where the signature lies beside the image, and needs no secret. An image that no rule names is refused. The four other images of
`shop` are let through by name, without a look: the list above holds their fingerprints.

Going back must not depend on a registry or on Sigstore. So [pods, scaling and an unchanged template are not sent to
it](../k8s/signature/when.json) (a `matchConditions` rule of the webhook, which Kubernetes applies itself), and the program is
not fetched again where it already is (`imagePullPolicy: IfNotPresent`).

[The try](../.github/scripts/signature.sh) asks for a release of the program and has to get no: before there is a rule, and
under a second rule that names another signer. Under that second rule, more pods of what runs and a pod made by hand have to
get in, and a changed template must not. While the release that `refuses` runs, the second rule is put on and the way
to the registry is cut for policy-controller: the release has to go back, with all of the old one ready. Then the second rule is
taken off, and a new release has to be kept out, for the cut alone, while one that needs no registry still gets in.

On 1 January 2027, in [the run of pull request 9](https://github.com/oplf-svg/k8s-platform-lab/actions/runs/53067334551), all of that came out as it has to:

- The release that `refuses` was let in, and had gone back 13 seconds later, with the other rule on and the way to the registry
  cut. The clients saw 54 errors of 6,500.
- With the way still cut, another image got in and a new release of the program did not: the webhook did not answer within its
  25 seconds. With the way back, it got in.

It is one run, so it does not show how often. The new release that was kept out was asked for as a dry run of a ReplicaSet, and
no Rollout made one. Only the way of policy-controller was cut: that the machine of the cluster needs no registry to go back was
not tried.

What it does not do, and what it costs:

- A new release needs `ghcr.io` to answer. Without it no new release of the program comes in.
- A pod made or changed by hand is not looked at, nor a ReplicationController. Only the list holds them: one fingerprint for
  the program, which gets in with that image or not at all. In this cluster only who runs it can make a pod by hand: neither
  the walker nor Argo Rollouts may. Argo Rollouts may change one.
- A template that was let in stays let in, also when the rule changes afterwards.
- [Its walls](../k8s/signature/network.yaml) leave port 443 open to every address: a NetworkPolicy cannot name a host. The
  server of the cluster it reaches on port 6443 in the private range of Docker only.
- The cut is of policy-controller's way out, not of the machine's.
- It looks at who built the image, not at what is in it, and not at the pods of `argo-rollouts` or its own.
- Only for the cluster in CI. No cloud has it.
