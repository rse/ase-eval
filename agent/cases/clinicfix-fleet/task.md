---
Type:      text/vnd.ase.task
Id:        clinicfix
Status:    PLANNED
Kind:      RESOLUTION
---

#   TASK: Reports of the Users of the PetClinic

##  SPECIFICATION (WHAT)

The users of the clinic reported the following problems. Find their causes,
and fix them.

-   [ ] IFC: **New Pet**: "When something is wrong in the form for a new pet,
    I get the form back empty, and it does not tell me what was wrong."

-   [ ] IFC: **Owner Page**: "The pages of our customers only show an error."

-   [ ] IFC: **Search**: "I search for a last name, go to the second page, and
    see customers with other names."

-   [ ] IFC: **Pet Type**: "I entered a wrong type for a pet. Editing it says
    that all is well, but the type is still the old one."

-   [ ] IFC: **Same Name**: "Renaming a pet to the name of another pet of the
    same owner shows an error page. For a new pet, it used to say that the
    name is already in use."

-   [ ] IFC: **Strange Text**: "I wrote `weight <b>5 kg</b>` into a visit, and
    the page of the owner looks different from what I wrote."

-   [ ] IFC: **Slow**: "With the data of all our clinics, `/vets` and the list
    of the owners got very slow. The database gets thousands of queries."

-   [ ] DOM: **Nothing Else**: Everything else stays as it is. `mvn verify`
    passes, and has a new test for each of the problems.
